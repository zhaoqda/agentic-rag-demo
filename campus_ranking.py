"""Bounded campus retrieval. Rank scores are never used as truth probabilities."""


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
    return candidates(texts, query, max(12, limit * 3), hybrid)[:limit]
