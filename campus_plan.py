"""Bounded trip planner. Only the guide supplies stop times. Buffers are user settings."""

from dataclasses import dataclass
from datetime import datetime, timedelta, time, timezone
from hashlib import sha256
import re
from zoneinfo import ZoneInfo

from campus_quick import CLOCK, minutes, periods, steps

SZ = ZoneInfo("Asia/Shanghai")


def now_sz():
    return datetime.now(SZ)


def timetable(entries, weekend, reverse):
    key = "XC-SHUTTLE-" + ("003" if weekend else "001" if reverse else "002")
    body = steps(entries.get(key, ""))
    if weekend:
        route = "龙岗 → 西丽" if reverse else "西丽 → 龙岗"
        match = re.search(re.escape(route) + r"：([^。\n]+)", body)
        values = re.findall(CLOCK, match[1]) if match else []
        if len(values) != 3 or "始发" not in match[1]:
            return key, []
        rows = [(values[0], values[1] if reverse else None, values[2])]
    else:
        rows = re.findall(rf"({CLOCK})\s*→\s*({CLOCK})\s*→\s*({CLOCK})", body)
    valid = [
        (a, b, c)
        for a, b, c in rows
        if minutes(a) < minutes(c) and (not b or minutes(a) <= minutes(b) <= minutes(c))
    ]
    return key, sorted(valid, key=lambda row: minutes(row[0]))


def parse_trip(text, now):
    q = text.casefold()
    if not re.search(r"龙岗|longgang|校车|shuttle|班车", q) or not re.search(
        r"几点起|起床|出发|上课|赶上|赶到|规划|行程|arrive|wake|plan|class|leave|before|之前|前到", q
    ):
        return None
    if re.search(r"昨天|昨日|yesterday|上周", q):
        return None
    day = now.date() + timedelta(
        days=2 if "后天" in q else int(bool(re.search(r"明天|明早|明晚|tomorrow", q)))
    )
    daymatch = re.search(r"(?:周|星期)([一二三四五六日天])", q)
    if daymatch:
        dest = "一二三四五六日".index(daymatch[1].replace("天", "日"))
        day = now.date() + timedelta(
            days=((dest - now.weekday()) % 7 if "下周" not in q else 7 - now.weekday() + dest)
        )

    def chinese_hour(m):
        digits = "零一二三四五六七八九"
        before, ten, after = m[1].replace("两", "二").partition("十")
        if not ten:
            return str(digits.index(before)) + "点"
        return str((digits.index(before) if before else 1) * 10 + digits.index(after)) + "点"

    q = re.sub(
        r"([一二两三四五六七八九]?十[一二三四五六七八九]?|[零一二两三四五六七八九])点", chinese_hour, q
    )
    match = re.search(
        r"(?<!\d)([01]?\d|2[0-3])(?:[:：点时]([0-5]\d|半)?|\s*([ap])\.?m\b|(?<=\d)(?=\s*(?:class|before)))",
        q,
    )
    target = None
    if match:
        h = int(match[1])
        if h < 12 and re.search(r"下午|晚上|明晚|\bpm\b|\dpm\b", q):
            h += 12
        if h == 12 and re.search(r"凌晨|\bam\b|\dam\b", q):
            h = 0
        target = time(h, 30 if match[2] == "半" else int(match[2] or 0))
    return dict(
        day=day,
        target=target,
        breakfast=bool(re.search(r"早餐|早饭|breakfast", q))
        and not re.search(r"不吃早|不要早餐|no breakfast|without breakfast", q),
        reverse=bool(re.search(r"从龙岗|回西丽|去西丽|龙岗.{0,5}西丽|from longgang|to xili", q)),
    )


@dataclass(frozen=True)
class Plan:
    events: tuple
    reason: str
    key: str
    breakfast_skipped: bool = False


def plan(
    entries, now, day, target, *, reverse=False, breakfast=False, walk=10, buffer=15, prep=20, weekend=None
):
    """Choose the latest still feasible service and back-schedule from its origin."""
    if weekend is None:
        weekend = day.weekday() >= 5
    key, rows = timetable(entries, weekend, reverse)
    if not rows or any("REV-" in entries.get(k, "") for k in (key, "XC-SHUTTLE-004")):
        return Plan((), "verify", key)
    midnight = datetime.combine(day, time(), SZ)

    def at(t):
        return midnight + timedelta(minutes=minutes(t))

    deadline = datetime.combine(day, target, SZ)
    if deadline <= now:
        return Plan((), "past", key)
    for dep, _, arr in reversed(rows):
        if at(arr) + timedelta(minutes=buffer) > deadline:
            continue
        leave = at(dep) - timedelta(minutes=walk + 5)
        if leave <= now:
            continue
        events = [("leave", leave), ("depart", at(dep)), ("arrive", at(arr)), ("target", deadline)]
        food = entries.get("XC-FOOD-001", "")
        meal = periods(steps(food))
        eat = leave - timedelta(minutes=15)
        can_eat = (
            breakfast
            and not reverse
            and len(meal) == 3
            and "REV-" not in food
            and at(meal[0][0]) <= eat
            and leave <= at(meal[0][1])
            and eat > now
        )
        if can_eat:
            events.insert(0, ("eat", eat))
        wake = events[0][1] - timedelta(minutes=prep)
        if wake >= now:
            events.insert(0, ("wake", wake))
        return Plan(tuple(events), "", key, breakfast and not can_eat)
    return Plan((), "late", key)


def metro_backup(entries, day, target, buffer):
    """Use the guide's full journey estimate without counting walking twice."""
    text = entries.get("XC-TRAFFIC-001", "")
    body = "".join(steps(text).split())
    m = re.search(r"校区→龙岗校区[，,]5号线换14号线[，,]全程约(\d+)分钟", body)
    if not m or "REV-" in text:
        return None
    duration = int(m[1])
    return datetime.combine(day, target, SZ) - timedelta(minutes=duration + buffer), duration


def calendar_file(result, reverse, now):
    if not result.events:
        raise ValueError("No feasible service")
    destination = "Xili" if reverse else "Longgang"

    def utc(dt):
        return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    first, last = result.events[0][1], result.events[-1][1]
    uid = sha256((utc(first) + destination + utc(last)).encode()).hexdigest()[:24]
    detail = r"\n".join(f"{dt:%H:%M} {name}" for name, dt in result.events)
    fields = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Xili Help Desk//Campus planner//EN",
        "BEGIN:VEVENT",
        f"UID:{uid}@xili.local",
        "DTSTAMP:" + utc(now),
        "DTSTART:" + utc(first),
        "DTEND:" + utc(last),
        "SUMMARY:Shuttle to " + destination + " (booking required)",
        "DESCRIPTION:" + detail,
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    # ASCII only, fold long iCalendar properties.
    return (
        "\r\n".join("\r\n ".join(line[i : i + 72] for i in range(0, len(line), 72)) for line in fields)
        + "\r\n"
    )


XILI_RELEASE = 3
