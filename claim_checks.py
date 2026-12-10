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


def explicit_buildings(value):
    value = _normalize(value)
    labels = {(match[1] or match[2]).translate(_DIGITS).upper() for match in _BUILDING.finditer(value)}
    # Campus labels such as 7B appear without 栋. Do not match A4 paper or 7pm.
    labels.update(label.upper() for label in re.findall(
        r"(?<![a-z0-9-])([0-9]{1,2}[a-z])(?![a-z0-9])", value))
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

    Deliberately avoid converting general numbers/dates/prices or guessing semantics.
    Cross-campus scope, omissions and negation are reviewed separately by the model.
    """
    return {
        "buildings": sorted(explicit_buildings(claim) - explicit_buildings(quote)),
        "times": sorted(explicit_times(claim) - explicit_times(quote)),
    }
