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


def candidates(texts, query, depth, hybrid, index):
    lexical = index.search(query, depth)
    semantic = hybrid.semantic(texts, query, depth) if hybrid else []
    if not semantic:
        return lexical
    # Weighted reciprocal rank fusion avoids comparing cosine with unbounded BM25.
    scores = {}
    for channel, weight in (([body for body, _ in lexical], 1.2), (semantic, 1.0)):
        for position, body in enumerate(channel, 1):
            scores[body] = scores.get(body, 0) + weight / (10 + position)
    return sorted(scores.items(), key=lambda pair: -pair[1])


# Routing vocabulary only. Each facet still searches the entire corpus.
_TOPICS = (
    r"健身房?|撸铁|力量训练|\bgym\b|work out",
    r"打球|球场|篮球|羽毛球|乒乓球|体育馆|basketball|badminton|sports arena",
    r"自习|图书馆|阅览室|\bstudy\b|library",
    r"研讨空间|研讨室|discussion room",
    r"校车|班车|shuttle", r"地铁|metro|subway", r"接驳巴士|接驳车",
    r"食堂|餐厅|canteen|cafeteria", r"一卡通|校园卡|campus card",
    r"打印|复印|print(?:ing)?", r"快递|parcel",
    r"热水|hot water", r"报修|维修|repair", r"洗衣|laundry",
    r"医务室|clinic", r"医院|hospital", r"心理咨询|counsel[l]?ing",
)


def facets(query):
    """Keep the full query for qualifiers. Never split destinations or building lists."""
    matches = [m for pattern in _TOPICS if (m := re.search(pattern, query, re.I))]
    if len(matches) < 2:
        return []
    return [m.group() for m in sorted(matches, key=lambda m: m.start())[:3]]


def rank_entries(texts, query, limit, hybrid=None):
    if not texts or not query.strip() or limit <= 0:
        return []
    from campus_knowledge import index_for
    index = index_for(texts)
    depth = max(12, limit * 3)
    ranked = rerank(candidates(texts, query, depth, hybrid, index), query)
    # Reserve up to two slots per detected topic without extra remote/model calls.
    # Full-query scope applies to each topic. Keep complete entries and deduplicate.
    selected = {}
    scores = dict(ranked)
    from campus_faq import matched_faq
    for match in matched_faq(texts, query):
        selected[match] = scores.get(match, 0)
    from campus_vocabulary import keyword_hints
    pools = []
    for topic in dict.fromkeys(keyword_hints(query) + facets(query)):
        pool = index.search(topic, depth)
        pools.append(rerank(pool, query))
    for position in range(2 if limit >= 6 else 1):
        for pool in pools:
            if len(pool) > position and pool[position][1] >= .5 * pool[0][1]:
                body = pool[position][0]
                selected[body] = scores.get(body, 0)
    for body, score in ranked:
        selected.setdefault(body, score)
    return list(selected.items())[:limit]


XILI_RELEASE = 3
