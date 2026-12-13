"""Public taxonomies only. Neither student free text nor external documents are executable rules."""
from dataclasses import dataclass
from datetime import date
import re

from campus_quality import topic
from campus_precision import canonical
from web_search import public_query

# Approved equivalent intents. A vote can activate an exact routing rule, never
# insert a string from a student, generate new facts, or bypass FAQ revision checks.
SEEDS = {
    9: ("food", "学校的饭堂在哪", "Where are the dining halls"),
    10: ("food", "饭堂吃啥比较值", "Any budget friendly canteen picks"),
    19: ("bus", "这边最近的地铁口在哪", "Which metro stop is nearest campus"),
    22: ("sport", "校内撸铁去哪栋", "Where can I lift on campus"),
    28: ("study", "想看书去哪里坐", "Where can I sit and study"),
    31: ("printing", "文档去哪儿打出来", "Where can I print my files"),
    35: ("shopping", "水果和日用品去哪买", "Where can I shop for fruit and groceries"),
}
ACTIONS = {
    "coverage": ("资料缺口 · 补查公开资料", "Coverage gap · find sources"),
    "stale": ("时效问题 · 对照新公告", "Freshness · compare notices"),
    "retrieval": ("召回不足 · 测试同义问法", "Retrieval · test paraphrases"),
    "generation": ("答案偏差 · 复查结论和引文", "Answer · inspect claims"),
    "verification": ("核验拦截 · 重放证据", "Verification · replay evidence"),
    "clarify": ("条件不明 · 增加追问", "Ambiguity · clarify scope"),
    "helpful": ("有帮助", "Helpful"),
}


def variants(number):
    _, zh, en = SEEDS[number]
    return (zh, "请问" + zh, zh + "呀", en, "Hi, " + en)


ROUTES = {canonical(q): (i, j) for i in SEEDS for j, q in enumerate(variants(i))}


def reliability(kind, stamp, title="", today=None):
    """Bounded ranking prior, never a probability or a fact verification."""
    weight = {"official": 100, "reviewed": 90, "corroborated": 85,
              "public": 75, "report": 50, "unknown": 30}.get(kind, 30)
    try:
        age = ((today or date.today()) - date.fromisoformat(stamp)).days
    except (TypeError, ValueError):
        age = -1
    horizon = 45 if re.search("班车|巴士|时刻|营业|开放|价格|hours|schedule", title, re.I) else 365
    return round(weight * (.7 if age < 0 else 1 - .45 * min(age / horizon, 1)), 1)


def source_kind(label):
    if re.search(r"非官方|未经官方|未获官方|unofficial|not official", label, re.I):
        return "report"
    if re.search(r"官方|《深圳大学城国际校区信息汇总|Official notice|公寓规定", label, re.I):
        return "official"
    if re.search(r"生活指南|Reviewed supplement|住户口述现场确认", label, re.I):
        return "reviewed"
    if "住户" in label:
        return "report"
    return "unknown"


@dataclass(frozen=True)
class Signal:
    group: str
    cause: str
    faq: int = 0
    variant: int = -1


def diagnose(turn, rating, rows):
    """Return a probable failure class. Ignore outages, credentials and private contexts."""
    r = turn.result
    if (rating not in {"useful", "wrong", "missing", "stale"} or not public_query(turn.question)
            or r.status == "error" or r.reason_code in {"web_unavailable", "private_query", "missing_personal_context"}):
        return None
    q = canonical(turn.question)
    by_id = {row["id"]: row for row in rows}
    number, variant = ROUTES.get(q, (0, -1))
    if not number:
        number = next((i for i, row in by_id.items() if q in
                       {canonical(row[k]) for k in ("zh", "en", "alias")}), 0)
    group = SEEDS[number][0] if number in SEEDS else topic(by_id.get(number, {}).get("zh", turn.question))
    wanted = set(by_id.get(number, {}).get("entries", []))
    seen = {loc for s in (*r.retrieved_sources, *r.sources, *r.candidates) for loc in s.locations}
    if rating == "useful":
        cause = "helpful"
    elif rating == "stale":
        cause = "stale"
    elif r.status == "unverified":
        cause = "verification"
    elif wanted and not wanted <= seen:
        cause = "retrieval"
    elif re.fullmatch(r"(?:在哪|几点|多少钱|怎么去|where|when|how much)", q):
        cause = "clarify"
    elif r.status in {"no_match", "insufficient"} or (not seen and rating == "missing"):
        cause = "coverage"
    else:
        cause = "generation"
    return Signal(group, cause, number, variant)
