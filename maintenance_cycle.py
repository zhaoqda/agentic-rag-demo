"""Operator-side maintenance. Network access is explicit and limited to public topics."""
import argparse
from datetime import date, timedelta
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

import requests

from campus_evolution import catalog, confirm_case, recheck, replay_cases, version
from campus_quality import priority
from campus_knowledge import parse_guide
from campus_sources import assemble
from documents import SourceChunk
from evaluation.guide_health import audit
from evolution_store import Store, phase, transition
from web_search import search_web

# Monitor public notices rather than the print portal's login shell.
# Never follow a URL taken from feedback or notice text.
PAGES = {"study": "https://library.cuhk.edu.cn/zh-hans/general",
         "printing": "https://itso.cuhk.edu.cn/page/318"}
SEARCH = {
    "bus": "香港中文大学 深圳 西丽 校区 穿梭巴士 最新时刻 通知",
    "food": "深圳大学城 国际校区 食堂 营业时间 通告",
    "sport": "深圳大学城 国际校区 体育设施 开放 公告",
    "study": "香港中文大学 深圳 西丽 图书馆 开放 通知",
    "shopping": "深圳 长岭陂 塘朗城 餐饮 店铺 营业 调整",
    "housing": "深圳大学城 国际校区 学生公寓 住宿 通知",
    "health": "深圳大学城 国际校区 医务室 服务时间 通告",
    "printing": "香港中文大学 深圳 西丽 打印 服务 通告",
    "laundry": "深圳大学城 国际校区 洗衣房 调整 通知",
    "network": "香港中文大学 深圳 校园网 服务 通告",
}


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.skip = True

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"}:
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.parts.extend(data.split())


def page(url):
    if url not in PAGES.values():
        raise ValueError("Unlisted endpoint")
    with requests.get(url, allow_redirects=False, timeout=(4, 8), stream=True) as response:
        if response.status_code != 200 or "text/html" not in response.headers.get("Content-Type", ""):
            raise ValueError("Unexpected response")
        parser = VisibleText()
        content = bytearray()
        for block in response.iter_content(32768):
            content.extend(block)
            if len(content) >= 1000000:
                break
        parser.feed(content.decode("utf-8", errors="ignore"))
    text = " ".join(parser.parts)
    if len(text) < 80 or re.search(r"captcha|access denied|安全验证", text, re.I):
        raise ValueError("Page unavailable")
    return SourceChunk(text[:5000], "Public monitor", url=url)


def record_page(store, group, src):
    parsed = urlsplit(src.url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or len(src.url) > 800 or not src.text.strip()):
        return None
    # An institutional host alone does not establish applicability to Xili.
    host = parsed.hostname
    official = host == "cuhk.edu.cn" or host.endswith(".cuhk.edu.cn")
    kind = "institutional_host" if official else "public"
    today = date.today().isoformat()
    text = " ".join(src.text.split())
    fingerprint = sha256(text.encode()).hexdigest()
    with store.transaction() as sql:
        old = sql("SELECT fingerprint,excerpt FROM xili_watch WHERE topic=? AND url=?",
                  (group, src.url)).fetchone()
        sql("""INSERT INTO xili_watch VALUES(?,?,?,?,?,?)
            ON CONFLICT(topic,url) DO UPDATE SET fingerprint=excluded.fingerprint,
            checked=excluded.checked,excerpt=excluded.excerpt,kind=excluded.kind""",
            (group, src.url, fingerprint, today, text[:500], kind))
        sql("DELETE FROM xili_watch WHERE checked < ?",
            ((date.today()-timedelta(days=90)).isoformat(),))
    if old and old[0] == fingerprint:
        return None
    return {"topic": group, "url": src.url, "host_type": kind, "checked": today,
            "change": "changed" if old else "first_seen", "before": old[1] if old else "",
            "excerpt": text[:500], "decision": "review_required"}


def compare_guide(store):
    """Detect silent changes, including removals. Keep only hashes of public entries."""
    html, _ = assemble()
    current = {e.entry_id: sha256(e.text.encode()).hexdigest()
               for e in parse_guide(html.decode("utf8"))}
    if not current:
        raise ValueError("Empty guide")
    with store.transaction() as sql:
        sql("CREATE TABLE IF NOT EXISTS xili_snapshot (entry TEXT PRIMARY KEY, fingerprint TEXT)")
        old = dict(sql("SELECT entry,fingerprint FROM xili_snapshot"))
        sql("DELETE FROM xili_snapshot")
        for key, stamp in current.items():
            sql("INSERT INTO xili_snapshot VALUES(?,?)", (key, stamp))
    return {"baseline": not old, "tracked": len(current),
            "added": sorted(current.keys()-old.keys()) if old else [],
            "removed": sorted(old.keys()-current.keys()),
            "changed": sorted(k for k in current.keys() & old.keys() if old[k] != current[k])}


def run(store, monitor=False, web=False):
    health = audit()
    guide_changes = compare_guide(store) if not health["errors"] else None
    decisions = recheck(store)
    stats = store.summary()
    scores = {k: 0 for k in SEARCH}
    for group, cause, n in stats["groups"]:
        if group in scores and cause != "helpful":
            scores[group] += priority(group, n)
    changes, errors = [], []
    if monitor:
        for group, url in PAGES.items():
            try:
                changes.append(record_page(store, group, page(url)))
            except (ValueError, requests.RequestException, OSError):
                errors.append(group)
    if web and os.getenv("TAVILY_API_KEY", "").strip():
        # Rotate equal-priority topics. One slot always rotates to avoid starvation.
        keys = list(scores)
        offset = date.today().toordinal() % len(keys)
        order = keys[offset:] + keys[:offset]
        for group in [order[0], *sorted(order[1:], key=lambda k: -scores[k])[:2]]:
            try:
                for src in search_web(SEARCH[group], limit=3):
                    changes.append(record_page(store, group, src))
            except (RuntimeError, ValueError, requests.RequestException):
                errors.append(group)
        mode = "enabled"
    else:
        mode = "missing_key" if web else "off"
    cases = replay_cases(store)
    return {"guide_changes": guide_changes, "case_misses": sum(not item["covered"] for item in cases),
            "audit": health, "route_checks": decisions, "discovery": mode,
            "unavailable": errors, "review": [x for x in changes if x],
            "case_count": len(stats["cases"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--monitor", action="store_true", help="Check the two listed public pages")
    parser.add_argument("--web", action="store_true", help="Up to three fixed Tavily queries")
    parser.add_argument("--confirm", type=int, metavar="FAQ", help="Save reviewed FAQ probes")
    parser.add_argument("--rollback", type=int, metavar="FAQ")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cases", action="store_true", help="Export approved replay probes only")
    args = parser.parse_args()
    store = Store()
    if args.confirm is not None:
        confirm_case(store, args.confirm)
    if args.rollback is not None:
        i = args.rollback
        rev = version(catalog()[i])
        with store.transaction() as sql:
            if phase(sql, i, rev) != "active":
                parser.error("No active route for this revision")
            transition(sql, i, rev, "rolled_back", "operator")
    if args.cases:
        report = replay_cases(store)
    else:
        report = run(store, args.monitor, args.web)
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(payload + "\n", encoding="utf8")
    else:
        print(payload)
    if not args.cases and report["audit"]["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
