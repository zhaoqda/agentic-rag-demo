"""Conservative, deterministic checks for explicit campus facts in a cited quote."""
import re
import unicodedata

_DIGITS = str.maketrans("一二三四五六七八九", "123456789")
_BUILDING = re.compile(r"(?<![\d\w])building\s+([0-9]+[a-z]?)\b|(?<![\d十百零〇])([0-9]+[a-z]?|[一二三四五六七八九])\s*(?:号?栋|楼栋)", re.I)
_BUILDING_LIST_EN = re.compile(r"\bbuildings?\s+([0-9]+[a-z]?(?:\s*(?:,|/|&|and)\s*[0-9]+[a-z]?)+)\b", re.I)
_BUILDING_LIST_ZH = re.compile(r"(?<![\d十百零〇])((?:[0-9]+[a-z]?|[一二三四五六七八九])(?:\s*(?:、|,|/|和|及|与)\s*(?:[0-9]+[a-z]?|[一二三四五六七八九]))+)\s*号?栋", re.I)
_BUILDING_NUMBER = re.compile(r"[0-9]+[a-z]?|[一二三四五六七八九]", re.I)
_TIME = re.compile(r"(?<![\d:])([01]?\d|2[0-3])(?::([0-5]\d)(?!\d)|\s*点(?:\s*([0-5]?\d)\s*分|\s*(半))?|(?:\s*([ap])\.?m\.?)(?![a-z]))(?:\s*([ap])\.?m\.?(?![a-z]))?", re.I)


def _normalize(value):
    return unicodedata.normalize("NFKC", value).casefold()


def _location_text(value):
    # 同一栋 / 同一层 express sameness, not a reference to Building 1 or Floor 1.
    return re.sub(r"同\s*一(?=\s*(?:栋|楼栋|层))", "同", _normalize(value))


def explicit_buildings(value):
    value = _location_text(value)
    labels = {(match[1] or match[2]).translate(_DIGITS).upper() for match in _BUILDING.finditer(value)}
    # Campus labels such as 7B appear without 栋. Do not match A4 paper or 7pm.
    labels.update(label.upper() for label in re.findall(
        r"(?<![a-z0-9-])([0-9]{1,2}[a-e])(?![a-z0-9])", value))
    for pattern in (_BUILDING_LIST_EN, _BUILDING_LIST_ZH):
        for match in pattern.finditer(value):
            labels.update(number.translate(_DIGITS).upper()
                          for number in _BUILDING_NUMBER.findall(match[1]))
    return labels


def explicit_times(value):
    times = set()
    for m in _TIME.finditer(_normalize(value)):
        hour = int(m[1])
        minute = int(m[2] or m[3] or (30 if m[4] else 0))
        meridiem = m[5] or m[6]
        if meridiem:
            if not 1 <= hour <= 12:
                continue
            hour = hour % 12 + (12 if meridiem == "p" else 0)
        # Chinese explicit afternoon/evening prefixes.
        elif hour < 12 and any(_normalize(value)[max(0, m.start()-3):m.start()].endswith(prefix)
                              for prefix in ("下午", "晚上", "傍晚")):
            hour += 12
        times.add((hour, minute))
    return times


def unsupported_explicit_facts(claim, quote):
    """Return only explicit facts that cannot be located in the selected quote.

    Only compare recognized units, building labels, clock times and floor numbers.
    Cross-campus scope, omissions and negation are reviewed separately by the model.
    """
    return {
        "buildings": sorted(explicit_buildings(claim) - explicit_buildings(quote)),
        "times": sorted(explicit_times(claim) - explicit_times(quote)),
        "quantities": sorted(quantities(claim) - quantities(quote)),
        "floors": sorted(floors(claim) - floors(quote)),
    }


def quantities(text):
    """Normalize only explicit units. Do not infer prices from unrelated numbers."""
    from decimal import Decimal
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", _normalize(text))
    currency = re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:元|块钱|rmb\b|cny\b|yuan\b)", text)
    currency += re.findall(r"(?:¥|\brmb|\bcny)\s*(\d+(?:\.\d+)?)", text)
    watts = re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(kw(?![a-z])|千瓦|瓦|watts?\b|w(?![a-z]))", text)
    return ({("CNY", Decimal(n)) for n in currency} |
            {("W", Decimal(n) * (1000 if unit in ("kw", "千瓦") else 1)) for n, unit in watts})


def floors(value):
    value = _location_text(value)
    found = re.findall(r"(?<![\d十])([一二三四五六七八九]|\d{1,2})\s*(?:楼(?!栋|下)|层)", value)
    found += re.findall(r"(?<![a-z0-9])(\d{1,2})(?:st|nd|rd|th)\s+floor", value)
    found += re.findall(r"\bfloor\s+(\d{1,2})\b", value)
    found += re.findall(r"(?<![a-z0-9])(\d{1,2})f(?![a-z0-9])", value)
    return {n.translate(_DIGITS) for n in found}



# Clock endpoints alone cannot establish a continuous opening period.
_CLOCK_PART = r"(?:[01]?\d|2[0-3]):[0-5]\d(?:\s*[ap]\.?m\.?)?|(?:1[0-2]|[1-9])\s*[ap]\.?m\.?|(?:[01]?\d|2[0-3])点(?:半|[0-5]?\d分)?"
_RANGE = re.compile(rf"(?<![\d:])({_CLOCK_PART})\s*(?:[-–—~至到]|to|until)\s*({_CLOCK_PART})(?!\d)", re.I)


def intervals(text):
    pairs = set()
    for m in _RANGE.finditer(_normalize(text)):
        start, end = explicit_times(m[1]), explicit_times(m[2])
        if start and end:
            pairs.add((next(iter(start)), next(iter(end))))
    return pairs


def scope_issue(claim, quote, source, query=""):
    """Reject specific contradictions even when all isolated numbers are present.

    Restrict campus policy checks to identified originals. Do not infer anything
    from absent fields. A model must still assess completeness and context.
    """
    c, q = _normalize(claim), _normalize(quote)
    ids = set(source.locations)
    uncertain = re.search(r"未核实|未确认|不确定|住户|转述|据说|未经证实|有差异|待核实|不保证|冲突|不一致|resident|unconfirmed|unverified|not confirmed|not verified|conflict|tentative", c)
    if re.search(r"西丽|xili", c) and re.search(r"龙岗|longgang", q) and not re.search(r"西丽|xili", q):
        if not re.search(r"龙岗|longgang|无法|不能|未确认|cannot", c):
            return "campus"
    if any(x.startswith("LG-") for x in ids) and re.search(r"西丽|xili", c) and not re.search(r"龙岗|longgang", c):
        return "campus"
    if ("XC-SPORT-001" in ids or "XC-FOOD-001" in ids or "XC-HEALTH-001" in ids) and intervals(c) - intervals(q):
        return "interval"
    if "XC-FOOD-001" in ids and explicit_times(c):
        meals = [label for label, word in (("早餐", "breakfast"), ("午餐", "lunch"), ("晚餐", "dinner"))
                 if label in c or word in c]
        if len(meals) == 1:
            slot = re.search(meals[0] + r"\s*([0-9][^;；。\n]+)", source.text)
            if slot and intervals(slot[1]) and explicit_times(c) - explicit_times(slot[1]):
                return "meal"
    if "XC-SPORT-001" in ids:
        buildings = explicit_buildings(c)
        if not buildings and explicit_times(c):
            buildings = explicit_buildings(query)
            if not buildings and not uncertain and len(explicit_buildings(source.text)) > 1:
                return "ambiguous_gym"
        if "5" in buildings and (not uncertain or re.search(r"官方确认|officially confirmed", c)):
            return "provenance"
        # Use each building's own schedule, never the neighbouring row on a long quote.
        listed = {}
        for line in source.text.splitlines():
            m = re.match(r"^\s*(3\s*栋|7B)\s*楼下", line, re.I)
            if m and intervals(line):
                listed["3" if m[1].startswith("3") else "7B"] = line
        for b in buildings.intersection(listed):
            if not uncertain and (explicit_times(c) - explicit_times(listed[b])
                                  or intervals(c) - intervals(listed[b])):
                return "gym_schedule"
        if not uncertain and re.search(r"全天|连续开放|24\s*(?:小时|hours?)|nonstop", c):
            return "continuous"
    if "XC-STUDY-001" in ids and re.search(r"24\s*(?:小时|h)|全天|通宵|overnight|around the clock", c):
        if not re.search(r"(?:一|1)\s*[楼层]|first floor|floor 1\b|\b1(?:st floor|f)\b", c):
            return "floor"
    if "XC-LAUNDRY-001" in ids and re.search(
            r"免费|不(?:另)?收费|不用钱|未收费|\bfree\b|no (?:extra )?charge", c):
        # Resident observations support actual usage, not a universal policy.
        if re.search(r"未核实|未确认|没有收费|不确定|未写明", _normalize(source.text)):
            attributed = re.search(r"住户|居民|\bresidents?\b", c)
            evidence = re.search(r"不另收费|不收费|未收费|免费|no (?:extra )?charge", q)
            blanket = re.search(r"全校|永久|一律|所有楼|校方规定|校方承诺|always|university policy|all buildings", c)
            if blanket or not (attributed and evidence):
                return "fee"
    if "XC-SHUTTLE-003" in ids and explicit_times(c):
        if "6d" in c and not uncertain and re.search(r"9:35|10:20", c):
            return "conflict"
        for a,b,route in (("西丽|xili", "龙岗|longgang", "西丽 → 龙岗"),
                          ("龙岗|longgang", "西丽|xili", "龙岗 → 西丽")):
            if re.search(rf"(?:{a})\s*(?:→|->|到|去|至|to)\s*(?:{b})", c):
                schedule = next((s for s in source.text.splitlines() if s.strip().startswith(route)), "")
                if schedule and explicit_times(c) - explicit_times(schedule) and not uncertain:
                    return "direction"
    return ""


XILI_RELEASE = 5
