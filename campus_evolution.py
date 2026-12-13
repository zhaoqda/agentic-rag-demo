"""Bounded self-improvement: only approved, version-bound FAQ routes may go live."""
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import os

from campus_faq import FAQ
from campus_precision import canonical, guide_answer
from campus_sources import assemble
from documents import read_document
from evolution_policy import ROUTES, SEEDS, diagnose, variants
from evolution_store import Store, phase, transition
from rag_core import retrieve_document


def catalog():
    return {row["id"]: row for row in json.loads(FAQ.read_text(encoding="utf8"))}


def version(row):
    # Do not carry old votes over to new evidence, translations or mappings.
    data = [row["revision"], variants(row["id"]) if row["id"] in SEEDS else []]
    return sha256(json.dumps(data).encode()).hexdigest()


def enabled():
    return os.environ.get("XILI_EVOLUTION", "on").lower() not in ("off", "0", "false")


def route(document, question, english, store=None):
    """Shared aliases are considered only AFTER the ordinary exact match fails."""
    item = ROUTES.get(canonical(question))
    if not item or not enabled():
        return None
    try:
        row = catalog()[item[0]]
        rev = version(row)
        store = store or Store()
        if store.status(item[0], rev) != "active":
            return None
        # The app's SQLite file may be separate from the scheduled worker.
        # Check freshness here too, before serving a retired route.
        from evaluation.guide_health import audit
        health = audit()
        problems = health["review"] + health["conflicts"]
        if health["errors"] or any(k in row["entries"] for k, _ in problems):
            with store.transaction() as sql:
                if phase(sql, item[0], rev) == "active":
                    transition(sql, item[0], rev, "rolled_back", "source_review")
            return None
        result = guide_answer(document, row["en" if english else "zh"], english)
        if result:
            return replace(result, retrieval_query=question), rev
    except Exception:
        # Feedback storage must never block normal answering or expose a DSN.
        return None
    return None


@dataclass(frozen=True)
class Verdict:
    ok: bool
    reason: str
    before: int = 0
    after: int = 0
    probes: int = 0
    answers: int = 0


def evaluate(number, document, checks, rows):
    """Replay the candidate on the bundled guide, never on a visitor's local edits."""
    from campus_quality import _coverage
    from evaluation.guide_health import audit
    if number not in SEEDS or number not in rows:
        return Verdict(False, "manual_only")
    row = rows[number]
    if any(c.conflict and c.entry in row["entries"] for c in checks):
        return Verdict(False, "conflict")
    health = audit()
    if health["errors"] or any(key in row["entries"] for key, _ in health["review"]):
        return Verdict(False, "source_review")
    if _coverage(document):
        return Verdict(False, "retrieval_regression")
    for original in rows.values():
        for lang in ("zh", "en"):
            answer = guide_answer(document, original[lang], lang == "en")
            if not answer or [s.locations[0] for s in answer.sources] != original["entries"]:
                return Verdict(False, "faq_regression")
    before = after = answers = 0
    for q in variants(number):
        if ROUTES.get(canonical(q), (None,))[0] != number or guide_answer(document, q):
            return Verdict(False, "existing_route")
        hits = retrieve_document(document, q)
        before += set(row["entries"]) <= {h.locations[0] for h in hits}
        for en in (False, True):
            candidate = guide_answer(document, row["en" if en else "zh"], en)
            expected = row["summary_en" if en else "guide_summary"]
            if (not candidate or not expected or expected not in candidate.answer or
                    [s.locations[0] for s in candidate.sources] != row["entries"]):
                return Verdict(False, "answer_regression")
            answers += 1
        after += 1
    return Verdict(after > before, "coverage_gain" if after > before else "no_gain",
                   before, after, len(variants(number)), answers)


def promote(store, number, expected):
    rows = catalog()
    if number not in rows or version(rows[number]) != expected:
        return Verdict(False, "revision_changed")
    data, checks = assemble()
    verdict = evaluate(number, read_document(data, "guide.html"), checks, rows)
    with store.transaction() as sql:
        if phase(sql, number, expected) != "base":
            return Verdict(False, "already_decided")
        counts = dict(sql("""SELECT cause,SUM(n) FROM xili_signals WHERE faq=? AND revision=?
            AND variant>=0 AND phase='base' GROUP BY cause""", (number, expected)))
        if counts.get("stale") or sum(counts.get(k, 0) for k in ("retrieval", "generation", "verification")) < 3:
            return Verdict(False, "insufficient_signals")
        if verdict.ok:
            for j in range(verdict.probes):
                sql("INSERT INTO xili_cases VALUES(?,?,?) ON CONFLICT DO NOTHING", (number, j, expected))
        transition(sql, number, expected, "active" if verdict.ok else "blocked", verdict.reason)
    return verdict


def contribute(turn, rating, store=None):
    """Explicit opt-in only. The transaction receives codes and counts, never the turn."""
    if not enabled():
        return "disabled"
    rows = catalog()
    sig = diagnose(turn, rating, rows.values())
    if not sig:
        return "skipped"
    store = store or Store()
    rev = version(rows[sig.faq]) if sig.faq else "general"
    served = getattr(turn, "route_version", "")
    if served and served != rev:
        return "skipped"
    outcome = store.record(sig, rev, bool(served))
    if outcome == "evaluate":
        return "active" if promote(store, sig.faq, rev).ok else "blocked"
    return outcome


def recheck(store):
    """Revalidate live routes after a source or code change. Keep the old cases."""
    rows = catalog()
    data, checks = assemble()
    doc = read_document(data, "guide.html")
    decisions = []
    for number, rev, state, _, _ in store.summary()["routes"]:
        if state != "active":
            continue
        verdict = (evaluate(number, doc, checks, rows)
                   if number in rows and version(rows[number]) == rev
                   else Verdict(False, "revision_changed"))
        if not verdict.ok:
            with store.transaction() as sql:
                if phase(sql, number, rev) == "active":
                    transition(sql, number, rev, "rolled_back", verdict.reason)
        decisions.append((number, verdict.reason))
    return decisions


def approved_questions(row):
    """Create probes from reviewed wording only. Negative indexes are canonical replays."""
    return {-1: row["zh"], -2: row["en"], -3: "请问" + row["zh"],
            -4: "Hi, " + row["en"]}


def confirm_case(store, number):
    """Operator confirmation adds regression probes, with no authority to release a route."""
    row = catalog()[number]
    rev = version(row)
    with store.transaction() as sql:
        count = sql("""SELECT SUM(n) FROM xili_signals WHERE faq=? AND revision=?
            AND cause<>'helpful'""", (number, rev)).fetchone()[0]
        if not count:
            raise ValueError("No reports for this FAQ revision")
        for index in approved_questions(row):
            sql("INSERT INTO xili_cases VALUES(?,?,?) ON CONFLICT DO NOTHING", (number, index, rev))


def replay_cases(store):
    """Replay current-version probes independently of historical student sessions."""
    rows = catalog()
    doc = read_document(assemble()[0], "guide.html")
    output = []
    for i, j, rev in store.summary()["cases"]:
        if i not in rows or version(rows[i]) != rev:
            continue
        row = rows[i]
        q = approved_questions(row)[j] if j < 0 else variants(i)[j]
        direct = guide_answer(doc, q, q.isascii())
        adapted = route(doc, q, q.isascii(), store) if j >= 0 else None
        answer = direct or (adapted and adapted[0])
        hits = answer.sources if answer else retrieve_document(doc, q, source_limit=6)
        ids = [s.locations[0] for s in hits]
        output.append({"id": i, "revision": rev, "question": q, "expected": row["entries"],
                       "found": ids, "covered": set(row["entries"]) <= set(ids),
                       "guide_answer": bool(answer)})
    return output
