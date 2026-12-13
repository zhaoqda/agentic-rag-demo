"""Lightweight Chinese and English lexical retrieval; no model downloads required."""

import math
import re
from collections import Counter
from typing import List, Tuple


def _tokens(text: str) -> List[str]:
    tokens = []
    for part in re.findall(r"[\u3400-\u9fff]+|[a-z0-9]+", text.lower()):
        if re.fullmatch(r"[\u3400-\u9fff]+", part):
            # Adjacent character pairs work with Chinese text without spaces.
            tokens.extend(part[i:i + 2] for i in range(len(part) - 1))
            if len(part) == 1:
                tokens.append(part)
        else:
            tokens.append(part)
    return tokens


class BM25Index:
    """Corpus-only inverted index. Questions and search results are never cached."""

    def __init__(self, chunks):
        self.texts = tuple(chunks)
        self.postings = {}
        lengths = []
        for i, text in enumerate(self.texts):
            counts = Counter(_tokens(text))
            lengths.append(sum(counts.values()))
            for term, count in counts.items():
                self.postings.setdefault(term, []).append((i, count))
        average = sum(lengths) / len(lengths) if lengths else 0
        for term, entries in self.postings.items():
            df = len(entries)
            idf = math.log(1 + (len(lengths) - df + .5) / (df + .5))
            self.postings[term] = tuple(
                (i, idf * count * 2.5 / (count + 1.5 * (.25 + .75 * lengths[i] / average)))
                for i, count in entries
            )

    def search(self, query, k):
        scores = Counter()
        for term in sorted(set(_tokens(query))):
            for i, weight in self.postings.get(term, ()):
                scores[i] += weight
        return [(self.texts[i], scores[i]) for i in sorted(scores, key=lambda i: (-scores[i], i))[:max(0, k)]]


def simple_retrieve(chunks: List[str], query: str, k: int = 3) -> List[Tuple[str, float]]:
    """Rank matching passages with BM25. Scores are not confidence percentages."""
    if k <= 0 or not chunks or not query.strip():
        return []
    return BM25Index(chunks).search(query, k)


XILI_RELEASE = 3
