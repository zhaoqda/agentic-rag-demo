"""Transactional aggregates and versioned route state. No messages or user identifiers."""
from contextlib import contextmanager
from datetime import date, timedelta
import os
from pathlib import Path
import sqlite3

from campus_quality import TOPICS
from evolution_policy import ACTIONS, SEEDS, variants

DEFAULT = Path(__file__).resolve().parent / ".xili-state" / "maintenance.sqlite3"


class Store:
    def __init__(self, path=None):
        self.path = str(path or os.environ.get("XILI_MAINTENANCE_DB") or DEFAULT)
        self.remote = self.path.startswith(("postgresql://", "postgres://"))

    @contextmanager
    def transaction(self):
        if self.remote:
            import psycopg
            db = psycopg.connect(self.path, connect_timeout=4, options="-c statement_timeout=8000")
        else:
            Path(self.path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            db = sqlite3.connect(self.path, timeout=3)

        def sql(statement, args=()):
            return db.execute(statement.replace("?", "%s") if self.remote else statement, args)

        try:
            if self.remote:
                sql("SELECT pg_advisory_xact_lock(1470914)")
            else:
                sql("BEGIN IMMEDIATE")
            sql("""CREATE TABLE IF NOT EXISTS xili_signals (
                day TEXT, topic TEXT, cause TEXT, faq INTEGER, variant INTEGER, revision TEXT,
                phase TEXT, n INTEGER NOT NULL,
                PRIMARY KEY(day,topic,cause,faq,variant,revision,phase))""")
            sql("""CREATE TABLE IF NOT EXISTS xili_routes (
                faq INTEGER, revision TEXT, state TEXT, changed TEXT, reason TEXT,
                PRIMARY KEY(faq,revision))""")
            sql("""CREATE TABLE IF NOT EXISTS xili_cases (
                faq INTEGER, variant INTEGER, revision TEXT,
                PRIMARY KEY(faq,variant,revision))""")
            sql("""CREATE TABLE IF NOT EXISTS xili_watch (
                topic TEXT, url TEXT, fingerprint TEXT, checked TEXT, excerpt TEXT, kind TEXT,
                PRIMARY KEY(topic,url))""")
            sql("DELETE FROM xili_signals WHERE day < ?", ((date.today()-timedelta(days=29)).isoformat(),))
            yield sql
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def status(self, faq, revision):
        with self.transaction() as sql:
            return phase(sql, faq, revision)

    def record(self, signal, revision, served):
        s = signal
        import re
        if ((revision != "general" and not re.fullmatch(r"[0-9a-f]{64}", revision))
                or s.group not in TOPICS or s.cause not in ACTIONS or type(s.faq) is not int
                or s.faq not in range(41) or (s.variant != -1 and
                (s.faq not in SEEDS or s.variant not in range(len(variants(s.faq)))))):
            raise ValueError("Invalid taxonomy")
        with self.transaction() as sql:
            current = phase(sql, s.faq, revision)
            stage = "active" if served else "base"
            sql("""INSERT INTO xili_signals VALUES(?,?,?,?,?,?,?,1)
                ON CONFLICT(day,topic,cause,faq,variant,revision,phase)
                DO UPDATE SET n=xili_signals.n+1""",
                (date.today().isoformat(), s.group, s.cause, s.faq, s.variant, revision, stage))
            if s.variant < 0 or current in {"rolled_back", "blocked"}:
                return "recorded"
            totals = dict(sql("""SELECT cause,SUM(n) FROM xili_signals
                WHERE faq=? AND revision=? AND phase=? AND variant>=0 GROUP BY cause""",
                              (s.faq, revision, stage)))
            if served and current == "active":
                bad = sum(totals.values()) - totals.get("helpful", 0)
                if bad >= 3 and bad * 2 >= sum(totals.values()):
                    transition(sql, s.faq, revision, "rolled_back", "negative_feedback")
                    return "rolled_back"
            if current == "base" and not served and not totals.get("stale") and sum(
                    totals.get(k, 0) for k in ("retrieval", "generation", "verification")) >= 3:
                return "evaluate"
            return "recorded"

    def summary(self):
        with self.transaction() as sql:
            return {
                "groups": list(sql("""SELECT topic,cause,SUM(n) FROM xili_signals
                    GROUP BY topic,cause HAVING SUM(n)>=3 ORDER BY SUM(n) DESC,topic,cause""")),
                "routes": list(sql("SELECT faq,revision,state,changed,reason FROM xili_routes ORDER BY faq")),
                "cases": list(sql("SELECT faq,variant,revision FROM xili_cases ORDER BY faq,variant")),
                "watch": list(sql("SELECT topic,url,checked,excerpt,kind FROM xili_watch ORDER BY checked DESC")),
            }


def phase(sql, faq, revision):
    row = sql("SELECT state FROM xili_routes WHERE faq=? AND revision=?", (faq, revision)).fetchone()
    return row[0] if row else "base"


def transition(sql, faq, revision, state, reason):
    sql("""INSERT INTO xili_routes VALUES(?,?,?,?,?)
        ON CONFLICT(faq,revision) DO UPDATE SET
        state=excluded.state,changed=excluded.changed,reason=excluded.reason""",
        (faq, revision, state, date.today().isoformat(), reason))
