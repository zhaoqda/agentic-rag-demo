"""Deterministic per-turn limits and evidence decisions. No classifier API call."""
from dataclasses import dataclass
from datetime import date, datetime
import re
from zoneinfo import ZoneInfo

from campus_knowledge import campus_source_details


@dataclass(frozen=True)
class Budget:
    local: int
    web: int
    repairs: int


def safety_question(q):
    return bool(re.search(r"用电|功率|电器|瓦数|禁用|违规|医[疗保]|用药|安全|消防|热水壶|电热壶|限电|"
                          r"\b(?:watts?|wattage|safety|medical|medication|prohibited|kettle)\b", q.casefold()))


def budget_for(question):
    q = question.casefold()
    if safety_question(q):
        # An outside listing cannot establish an internal rule.
        return Budget(3, 1, 2)
    if re.search(r"附近|周边|校外|比较|对比|哪家|最新|现在|今天|明天|实时|临时|价格|多少钱|"
                 r"\b(?:nearby|near|around|outside|off[- ]campus|compare|today|tonight|tomorrow|latest|currently|now|prices?|costs?)\b", q):
        return Budget(3, 3, 2)
    if len(re.findall(r"在哪|哪里|几点|怎么|多少|是否|能否|如何|何时|\b(?:where|when|how|what)\b", q)) >= 2:
        return Budget(3, 2, 2)
    return Budget(2, 1, 1)


def today_cn():
    return datetime.now(ZoneInfo("Asia/Shanghai")).date()


def stale(text, today=None):
    _, origin, stamp = campus_source_details(text)
    try:
        age = ((today or today_cn()) - date.fromisoformat(stamp)).days
    except ValueError:
        return True
    return not origin or not 0 <= age <= 90


def relevant(check, question):
    """A disagreement about one building's hours does not affect gym locations."""
    q = question.casefold()
    if "Gym hours" in check.field:
        if not re.search(r"时间|时段|几点|开门|关门|开放|营业|什么时候|hours?|open|clos|when|\d+点", q):
            return False
        from claim_checks import explicit_buildings
        buildings = explicit_buildings(q)
        return not buildings or check.field.split()[1].upper() in buildings
    if "Estimated arrival" in check.field:
        return bool(re.search(r"时刻|时间|几点|到达|经停|6d|到站|arriv|when|timetable|schedule", q))
    return True


def needs_review(note, checks, question, today=None):
    ids = {s.locations[0] for s in note.sources if s.locations}
    return (any(stale(s.text, today) for s in note.sources)
            or any(c.entry in ids and c.conflict and relevant(c, question) for c in checks))


def priority(check):
    """Compare only observations of the same field. Checked dates are not effective dates."""
    groups = (("official_notice", "official"), ("official", "guide"), ("resident", "resident"))
    for kind, label in groups:
        rows = [r for r in check.rows if r["kind"] == kind]
        if rows:
            values = {r["value"] for r in rows}
            if len(values) == 1:
                return label, rows[0]["value"]
            return "unresolved", None
    return "historical", None


RULES = (
    "\n同一地点、事项和适用时间内，先看明确生效的校方新通知，再看校方指南、住户直接记录。"
    "旧版不能证明现状。checked 和检索日期不是生效日期。相同优先级冲突且无生效依据时明确未决。"
    "校外场所优先对应机构官网，其次第三方。网页不能证明校内规定。核对日期过久的资料只能说明当时情况。"
    "冲突字段说明仅作核对提示，引用必须来自编号原文。若答案给出优先值，仍须说明影响该结论的差异。\n"
)


def evidence_policy(sources, checks, question):
    """Produce side information without modifying quoted text or reassigning IDs."""
    ids = {loc for s in sources if not s.url for loc in s.locations}
    notes = []
    for c in checks:
        if c.entry in ids and c.conflict and relevant(c, question):
            label, value = priority(c)
            notes.append(f"{c.entry} {c.zh} 冲突 / {label} / {value or '不能选定'}")
    for i, s in enumerate(sources, 1):
        if not s.url and s.locations and s.locations[0].startswith(("XC-", "SZ-")) and stale(s.text):
            notes.append(f"来源 {i} 核对日期异常或超过90天，需补查时效")
    return RULES + "\n".join(notes) + "\n"
