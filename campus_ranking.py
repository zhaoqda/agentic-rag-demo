"""Bounded campus retrieval. Rank scores are never used as truth probabilities."""


from datetime import date
import re

from retrieval import _tokens


def rerank(rows, query, today=None):
    """Small bounded adjustments within the retrieved pool. Keep conflicting rows."""
    from campus_knowledge import campus_source_details
    today = today or date.today()
    terms = set(_tokens(query))
    xili = bool(re.search(r"西丽|xili", query, re.I))
    longgang = bool(re.search(r"龙岗|longgang", query, re.I))
    nearby = bool(re.search(r"周边|附近|校外|nearby|around|off.campus", query, re.I))
    output = []
    for text, score in rows:
        title, source, checked = campus_source_details(text)
        code = title.lstrip("【").split("-")[0]
        overlap = terms.intersection(_tokens(title.partition(" ")[2]))
        factor = 1 + .12 * len(overlap) / max(len(terms), 1)
        if xili != longgang and code in ("XC", "LG"):
            factor *= 1.08 if (code == "XC") == xili else .65
        if code == "SZ":
            factor *= 1.12 if nearby else .92
        # A guide entry may combine official and resident records. Boost availability
        # of primary evidence only; the critic must check attribution per claim.
        if re.search(r"官方|《深圳大学城国际校区信息汇总|Official notice", source, re.I):
            factor *= 1.04
        try:
            age = (today - date.fromisoformat(checked)).days
        except ValueError:
            age = -1
        if 0 <= age < 365:
            factor *= 1 + .03 * (1 - age / 365)
        output.append((text, score * factor))
    return sorted(output, key=lambda pair: -pair[1])


def window_owners(texts):
    """Map overlapping embedding inputs back to every original citation unit."""
    owners = {}
    for text in texts:
        for start in range(0, len(text), 240):
            window = text[start:start + 300]
            if window.strip():
                owners.setdefault(window, []).append(text)
            if start + 300 >= len(text):
                break
    return owners


class HybridCampusRetriever:
    """A per-request wrapper over the session's reusable vector index."""

    def __init__(self, vector):
        self.vector = vector
        self.degraded = vector is None

    def semantic(self, texts, query, depth):
        if self.degraded:
            return []
        owners = window_owners(texts)
        try:
            hits = self.vector.search(list(owners), query, k=min(len(owners), depth * 3))
            return list(dict.fromkeys(body for window, _ in hits for body in owners[window]))[:depth]
        except Exception:
            # Optional local model or index failure must not interrupt lexical retrieval.
            self.degraded = True
            return []

    def search(self, texts, question, k=3):
        return rank_entries(texts, question, k, self)


def candidates(texts, query, depth, hybrid):
    from campus_knowledge import lexical_rank
    lexical = lexical_rank(texts, query, depth)
    semantic = hybrid.semantic(texts, query, depth) if hybrid else []
    if not semantic:
        return lexical
    # Weighted reciprocal rank fusion avoids comparing cosine with unbounded BM25.
    scores = {}
    for channel, weight in (([body for body, _ in lexical], 1.2), (semantic, 1.0)):
        for position, body in enumerate(channel, 1):
            scores[body] = scores.get(body, 0) + weight / (10 + position)
    return sorted(scores.items(), key=lambda pair: -pair[1])


def rank_entries(texts, query, limit, hybrid=None):
    if not texts or not query.strip() or limit <= 0:
        return []
    return rerank(candidates(texts, query, max(12, limit * 3), hybrid), query)[:limit]
