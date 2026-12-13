"""Read text and image descriptions from the shared campus guide."""

from contextlib import contextmanager
from contextvars import ContextVar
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


class GuideIndex:
    def __init__(self, texts):
        from retrieval import BM25Index
        self.body = BM25Index(texts)
        self.fields = []
        for weight, extract in ((2, lambda t: t.partition("answer_steps")[0]),
                                (3, lambda t: t.splitlines()[0])):
            mapping = {}
            for body in texts:
                mapping.setdefault(extract(body), []).append(body)
            self.fields.append((weight, BM25Index(mapping), mapping))

    def search(self, query, limit):
        scores = dict(self.body.search(query, len(self.body.texts)))
        for weight, index, mapping in self.fields:
            for field, score in index.search(query, len(mapping)):
                for body in mapping[field]:
                    scores[body] = scores.get(body, 0) + score * weight
        if re.search("龙岗|longgang", query, re.I):
            for body in scores:
                if body.startswith("【LG-"):
                    scores[body] *= 2
        return sorted(scores.items(), key=lambda pair: -pair[1])[:limit]


_public_index = None


def prepare_public_index(texts):
    """Only called for the bundled guide, never uploads or session annotations."""
    global _public_index
    if _public_index is None or _public_index.body.texts != tuple(texts):
        _public_index = GuideIndex(texts)


def index_for(texts):
    current = _checked_index.get() or _public_index
    if current is not None and current.body.texts == tuple(texts):
        return current
    return GuideIndex(texts)


def lexical_rank(texts, query, limit):
    return index_for(texts).search(query, limit)


def campus_source_details(text):
    """Recover the display title and source metadata from the canonical guide entry."""
    def field(name):
        match = re.search(r"(?m)^" + name + r"\s*[:：]\s*(.*?)(?=\n(?:source|verified_at|confidence|caveats)\b|$)", text, re.S)
        return " ".join(match.group(1).split()) if match else ""

    source = field("source")
    if not source:
        match = re.search(r"来源[:：]\s*([^\n]+)", text)
        source = match.group(1).strip() if match else ""
    title = text.splitlines()[0]
    checked = field("verified_at")
    if not checked and title.startswith("【"):
        # Legacy guide headings put the recording date after the last delimiter.
        match = re.search(r"｜(?:核对于\s*)?(\d{4}-\d{2}-\d{2})】$", title)
        if match:
            checked = match[1]
    return title, source, checked


XILI_RELEASE = 3


_checked_index = ContextVar("review_index", default=None)


@contextmanager
def temporary_index(texts):
    token = _checked_index.set(GuideIndex(texts))
    try:
        yield
    finally:
        _checked_index.reset(token)
