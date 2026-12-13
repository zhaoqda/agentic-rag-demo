"""Assemble a versioned corpus without editing the original guide."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re

from campus_knowledge import GUIDE_PATH, parse_guide
from documents import read_document

SOURCE_VIEW_VERSION = 2


KINDS = {
    "official_notice": ("校方生效通知", "Effective campus notice"),
    "official": ("官方附件", "Official notice"),
    "resident": ("住户记录", "Resident report"),
    "previous": ("旧版资料", "Earlier version"),
}


@dataclass(frozen=True)
class Check:
    entry: str
    field: str
    zh: str
    rows: tuple

    @property
    def conflict(self):
        return len({row["value"] for row in self.rows}) > 1

    @property
    def key(self):
        return digest(json.dumps([self.entry, self.field, self.rows], sort_keys=True))

    def summary(self, english):
        heading = self.field if english else self.zh
        return heading + " — " + " / ".join(
            f'{KINDS[r["kind"]][english]} {r["value"]}' for r in self.rows)


def digest(text):
    return sha256(text.encode()).hexdigest()[:16]


def review_id(key):
    return f"REV-{int(key, 16) % 100000000:08}"


def read_facts(paths, entry_ids):
    grouped = defaultdict(list)
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        date.fromisoformat(data["checked"])
        if data["kind"] not in KINDS:
            raise ValueError(f"Unknown source type in {path.name}")
        for fact in data["facts"]:
            key = (fact["entry"], fact["field"])
            if key[0] not in entry_ids or not fact["value"].strip():
                raise ValueError(f"Invalid fact in {path.name}: {key}")
            if any(row["source"] == data["source"] for row in grouped[key]):
                raise ValueError(f"Duplicate source for {key}")
            grouped[key].append(dict(fact, source=data["source"], kind=data["kind"],
                                     checked=data["checked"], file=path.name))
    return grouped


def article(entry_id, title, text, source, checked=""):
    return (f'<article data-entry-id="{entry_id}"><h2>{entry_id} {escape(title)}</h2>'
            f'<p>answer_steps</p><p>{escape(text)}</p><p>source</p><p>：{escape(source)}</p>'
            f'<p>verified_at</p><p>：{escape(checked)}</p></article>')


def supplemental_html(path):
    if path.suffix.lower() == ".html":
        # Re-serialize the text so imported files cannot bring scripts or styles into the app.
        return "".join(f'<article data-entry-id="{e.entry_id}"><pre>{escape(e.text)}</pre></article>'
                       for e in parse_guide(path.read_text(encoding="utf-8")))
    name = path.with_suffix(".txt").name if path.suffix.lower() == ".md" else path.name
    doc = read_document(path.read_bytes(), name)
    if not doc.passages:
        raise ValueError(f"No extractable text in {path.name}")
    articles = []
    for index, passage in enumerate(doc.passages, 1):
        location = ", ".join(map(str, passage.pages or passage.locations))
        number = int(digest(f"{path.name}:{index}"), 16) % 100000000
        articles.append(article(f"DOC-{number:08}", path.stem, passage.text,
                                f"{path.name} · {location}"))
    return "".join(articles)


def assemble(guide=GUIDE_PATH, updates=()):
    """Link typed observations by guide ID. Keep unrelated documents independently searchable."""
    original = guide.read_text(encoding="utf-8")
    folder = guide.parent / "sources"
    files = sorted(folder.glob("*"))
    extra = [supplemental_html(p) for p in files
             if p.suffix.lower() in {".txt", ".md", ".pdf", ".docx", ".html"}]
    extra.extend(updates)
    html = original.replace("</main>", "\n".join(extra) + "\n</main>", 1)
    entries = parse_guide(html)
    ids = {e.entry_id for e in entries}
    facts = read_facts([p for p in files if p.suffix == ".json"], ids)
    checks = []
    additions = defaultdict(list)
    from campus_faq import append_faq
    append_faq(guide, ids, additions)
    linked = set()
    for item in entries:
        if not item.entry_id.startswith("REV-"):
            continue
        parent = re.match(r"REV-\d+ \[([A-Z0-9-]+)\]", item.text)
        if parent and parent[1] in ids and not parent[1].startswith("REV-"):
            # Keep a reviewed annotation next to its evidence, not in a competing retrieval slot.
            additions[parent[1]].append(f"<pre>{escape(item.text)}</pre>")
            linked.add(item.entry_id)
    # Include companion fields for context even when only one source covers them.
    compared = {entry for (entry, _), rows in facts.items() if len(rows) > 1}
    for (entry, field), rows in facts.items():
        rank = {"official_notice": 0, "official": 1, "resident": 2, "previous": 3}
        rows.sort(key=lambda r: r["checked"], reverse=True)
        rows.sort(key=lambda r: rank[r["kind"]])
        check = Check(entry, field, rows[0]["zh"], tuple(rows))
        if entry in compared:
            checks.append(check)
        for row in rows:
            line = (f'{check.zh} / {field} | {KINDS[row["kind"]][1]} | {row["value"]} | '
                    f'{row["source"]} | {row["file"]} | checked {row["checked"]}')
            additions[entry].append(f"<p>{escape(line)}</p>")

    def join(match):
        if match[2] in linked:
            return ""
        return match[1] + "".join(additions[match[2]]) + "</article>"
    html = re.sub(r'(<article\b[^>]*data-entry-id="([^"]+)"[^>]*>.*?)</article>', join, html, flags=re.S)
    if guide == GUIDE_PATH and not updates:
        from campus_knowledge import prepare_public_index
        prepare_public_index([e.text for e in parse_guide(html)])
    return html.encode(), checks


XILI_RELEASE = 3
