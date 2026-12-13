"""Retrieve linked originals, never a prewritten FAQ answer."""
from datetime import date
from functools import lru_cache
from html import escape
import json
from pathlib import Path

from retrieval import _tokens


FAQ = Path(__file__).with_name("campus") / "faq.json"


def append_faq(guide, ids, additions):
    path = guide.with_name("faq.json")
    if not path.is_file():
        return
    seen = set()
    for row in json.loads(path.read_text(encoding="utf-8")):
        refs = row["entries"]
        if row["id"] in seen or not refs or not set(refs) <= ids:
            raise ValueError(f"Duplicate or unlinked FAQ {row['id']}")
        seen.add(row["id"])
        stamp = date.fromisoformat(row["recorded"]).isoformat()
        if row["supplement"]:
            label = f'{row["source"]} · 记录于 {stamp} · '
            links = " ".join(row.get("links", []))
            body = (label + row["supplement"] + " " + links).rstrip()
            additions[refs[0]].append("<p>" + escape(body) + "</p>")


@lru_cache(maxsize=1)
def _patterns(payload):
    return [(r["entries"], r.get("anchors", []),
             [(v.casefold(), set(_tokens(v))) for v in (r["zh"], r["alias"], r["en"])])
            for r in json.loads(payload)]


def matched_faq(texts, query):
    """Use high-overlap question variants to nominate articles in this guide only."""
    by_id = {text.split(maxsplit=1)[0]: text for text in texts if text.strip()}
    if not any(code.startswith(("XC-", "SZ-")) for code in by_id) or not FAQ.is_file():
        return []
    tokens = set(_tokens(query))
    if not tokens:
        return []
    best, candidate = .76, []
    rows = _patterns(FAQ.read_bytes())
    unique_hits = set()
    scoped = any(place in query.casefold() for place in ("龙岗", "longgang", "西校区"))
    for refs, anchors, variants in rows:
        targets = [by_id[ref] for ref in refs if ref in by_id]
        if not targets:
            continue
        # A distinctive keyword helps short, colloquial requests. Avoid guessing
        # a single topic when several independent entries match.
        for key in anchors:
            if (key.casefold() in tokens if key.isascii() else key in query):
                unique_hits.add(targets[0])
        for variant, other in variants:
            if query.strip().casefold() == variant.casefold():
                return targets
            if scoped:
                continue
            common = len(tokens & other)
            if common < 2:
                continue
            ratio = 2 * common / (len(tokens) + len(other))
            if ratio > best:
                best, candidate = ratio, targets[:1]
    if scoped:
        return []
    return candidate or (list(unique_hits) if len(unique_hits) == 1 else [])


def faq_revision(row, entries):
    """Bind bilingual reading notes to exact evidence, independent of the model."""
    from hashlib import sha256
    parts = [row["zh"], row["en"], row["guide_summary"], row["supplement"]]
    parts.extend(entries.get(key, "") for key in row["entries"])
    evidence = sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()
    # The English note, alternate wording and ordered references also affect what readers see.
    payload = "\n".join((evidence, row["summary_en"], row["alias"], ",".join(row["entries"])))
    return sha256(payload.encode()).hexdigest()


def reading_note(row, entries, english):
    if not all(key in entries for key in row["entries"]) or row.get("revision") != faq_revision(row, entries):
        return ""
    return row.get("summary_en" if english else "guide_summary", "")

def exact_english_query(question):
    """Use curated bilingual question pairs only for exact, standalone matches."""
    if not FAQ.is_file():
        return ""
    for row in json.loads(FAQ.read_text(encoding="utf-8")):
        if row["en"].strip().casefold() == question.strip().casefold():
            return row["zh"]
    return ""


XILI_RELEASE = 3
