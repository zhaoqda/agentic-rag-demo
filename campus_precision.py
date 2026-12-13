"""Short, version-checked guide answers for unambiguous questions.

No semantic nearest-neighbour answer selection. Extra conditions go to the
normal evidence loop. The original guide passages remain available in the UI.
"""
import json
import re
from unicodedata import normalize

from campus_faq import FAQ, reading_note
from documents import SourceChunk
from grounding import AnswerResult


def canonical(text):
    text = normalize("NFKC", text).casefold().strip()
    return re.sub(r"\s+", " ", text).rstrip("?.!。 ")


# A short variant can select a topic but cannot override a campus, time or negation.
_VARIANTS = {
    3: ("电费有免费额度吗", "水电费怎么交", "电费怎么交"),
    4: ("宿舍限电多少瓦", "宿舍功率上限是多少", "宿舍可以用电热壶吗", "Can I bring a kettle?"),
    5: ("洗衣烘干收费吗", "洗衣机收费吗", "烘干机收费吗", "洗衣房收费吗", "洗衣烘干免费吗",
        "洗衣烘干要钱吗", "洗衣机和烘干机收费吗", "Is laundry free?", "Is drying free?"),
    6: ("宿舍要买路由器吗", "Do I need a router?"),
    9: ("西丽食堂在哪里", "西丽有哪些食堂"),
    10: ("食堂有什么好吃的", "食堂有啥好吃的", "西丽食堂有什么好吃的", "食堂有什么推荐",
         "食堂哪家好吃又实惠", "食堂推荐", "What’s good at the canteen?", "What's good at the canteen?",
         "What should I eat at the canteen?"),
    11: ("食堂几点开饭", "食堂几点关门", "食堂晚餐几点结束", "When is dinner served?"),
    19: ("离学校最近的地铁站是哪个", "最近的地铁站是哪个"),
    22: ("西丽哪里能健身", "西丽有哪些健身房", "西丽校内有哪些健身房", "Where are the gyms on campus?"),
    28: ("西丽哪里能自习", "Where can I study on campus?"),
    29: ("西丽哪里能通宵自习", "哪里能通宵自习", "Where can I study overnight?"),
    31: ("打印机在哪", "哪里能打印", "在哪里打印", "Where can I print?"),
}


def _gym_hours(q):
    """Remove exactly one supported building, then match the whole question."""
    pattern = r"(?<![0-9a-z])(?:building\s+(?:3|5|7b)(?![0-9a-z])|(?:3|5|三|五)\s*栋|7b(?![a-z0-9])(?:\s*栋)?)"
    rest, count = re.subn(pattern, " ", q)
    if count != 1:
        return False
    rest = canonical(rest.strip(" ·"))
    return bool(re.fullmatch(
        r"(?:西丽(?:校区)?)?\s*健身房\s*(?:开放时间|几点(?:开门|关门|开放|开门和关门))"
        r"|(?:when|what time) does (?:the )?gym (?:open|close)|(?:the )?gym hours", rest))


def guide_answer(document, query, english=False):
    if not FAQ.is_file() or not document.filename.lower().endswith(".html"):
        return None
    q = canonical(query)
    rows = json.loads(FAQ.read_text(encoding="utf-8"))
    matched = [r for r in rows if q in {
        canonical(v) for v in (r["zh"], r["en"], *_VARIANTS.get(r["id"], ()))
    }]
    gym = _gym_hours(q)
    if gym:
        matched = [r for r in rows if r["id"] == 23 and r["entries"] == ["XC-SPORT-001"]]
    if len(matched) != 1:
        return None
    row = matched[0]
    index = {p.locations[0]: p for p in document.passages if p.locations}
    if any(k not in index for k in row["entries"]):
        return None
    entries = {k: index[k].text for k in row["entries"]}
    body = reading_note(row, entries, english)
    if not body or any("REV-" in text for text in entries.values()):
        return None
    if gym:
        from campus_quick import focused_text
        from claim_checks import explicit_buildings
        body = focused_text(q, "XC-SPORT-001", entries["XC-SPORT-001"],
                            lambda zh, en: en if english else zh)
        if not body:
            return None
        if "3" in explicit_buildings(q):
            body += ("\n\nResidents report different hours. Check the posted notice."
                     if english else "\n\n住户记录与官方时段有出入，临时调整请看现场公告。")
    if (not english and row["supplement"] and row["id"] != 39
            and row["supplement"] not in body):
        body += "\n\n" + row["source"] + " · " + row["supplement"]
    sources = tuple(SourceChunk(index[k].text, document.filename,
                                index[k].pages, index[k].locations) for k in row["entries"])
    return AnswerResult(body, "guide", sources=sources, retrieval_query=query,
                        reason_code="matched_guide_note")


XILI_RELEASE = 4
