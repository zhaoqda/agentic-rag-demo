"""Read text and image descriptions from the shared campus guide."""

from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
import re


GUIDE_PATH = Path(__file__).resolve().parent / "campus/guide.html"


@dataclass(frozen=True)
class CampusEntry:
    entry_id: str
    text: str


class _GuideParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.entries = []
        self.entry_id = None
        self.parts = []
        self.ignored = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"script", "style"}:
            self.ignored = tag
        if self.ignored:
            return
        if tag == "article":
            entry_id = attributes.get("data-entry-id", "")
            if self.entry_id is not None or not re.fullmatch(r"[A-Z]{2,8}(?:-[A-Z]{2,12})?-[0-9]{2,8}", entry_id):
                raise ValueError("校园指南条目必须有唯一的 data-entry-id。")
            self.entry_id, self.parts = entry_id, []
        if self.entry_id and tag == "img":
            alt = attributes.get("alt", "").strip()
            if alt:
                self.parts.append("图片说明：" + alt)

    def handle_data(self, data):
        if self.entry_id and not self.ignored and data.strip():
            self.parts.append(data.strip())

    def handle_endtag(self, tag):
        if tag == self.ignored:
            self.ignored = None
            return
        if self.ignored or tag != "article" or self.entry_id is None:
            return
        if not self.parts or any(e.entry_id == self.entry_id for e in self.entries):
            raise ValueError("校园指南含空条目或重复编号。")
        self.entries.append(CampusEntry(self.entry_id, "\n".join(self.parts)))
        self.entry_id = None


def parse_guide(html):
    parser = _GuideParser()
    parser.feed(html)
    parser.close()
    if parser.entry_id is not None or not parser.entries:
        raise ValueError("校园指南缺少完整条目。")
    return parser.entries


def load_entries():
    return parse_guide(GUIDE_PATH.read_text(encoding="utf-8"))


def rank_campus_texts(texts, query, limit):
    from campus_ranking import rank_entries
    return rank_entries(texts, query, limit)


def lexical_rank(texts, query, limit):
    """Rank complete campus entries, favoring their title and common question patterns."""
    from retrieval import simple_retrieve

    text_scores = dict(simple_retrieve(texts, query, k=len(texts)))
    headers, titles = {}, {}
    for body in texts:
        header = body.partition("answer_steps")[0]
        headers.setdefault(header, []).append(body)
        titles.setdefault(body.splitlines()[0], []).append(body)
    for header, score in simple_retrieve(list(headers), query, k=len(headers)):
        for body in headers[header]:
            text_scores[body] = text_scores.get(body, 0) + score * 2
    for title, score in simple_retrieve(list(titles), query, k=len(titles)):
        for body in titles[title]:
            text_scores[body] = text_scores.get(body, 0) + score * 3
    if "龙岗" in query:
        for body in text_scores:
            if body.startswith("【LG-"):
                text_scores[body] *= 2
    return sorted(text_scores.items(), key=lambda item: item[1], reverse=True)[:limit]


def campus_source_details(text):
    """Recover the display title and source metadata from the canonical guide entry."""
    def field(name):
        match = re.search(r"(?m)^" + name + r"\s*[:：]\s*(.*?)(?=\n(?:source|verified_at|confidence|caveats)\b|$)", text, re.S)
        return " ".join(match.group(1).split()) if match else ""

    source = field("source")
    if not source:
        match = re.search(r"来源[:：]\s*([^\n]+)", text)
        source = match.group(1).strip() if match else ""
    return text.splitlines()[0], source, field("verified_at")
