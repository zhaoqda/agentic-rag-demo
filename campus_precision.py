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
    5: ("洗衣烘干收费吗", "洗衣机收费吗", "烘干机收费吗", "洗衣房收费吗", "Is laundry free?"),
    6: ("宿舍要买路由器吗", "Do I need a router?"),
    9: ("西丽食堂在哪里", "西丽有哪些食堂"),
    11: ("食堂几点开饭", "食堂几点关门", "食堂晚餐几点结束", "When is dinner served?"),
    19: ("离学校最近的地铁站是哪个", "最近的地铁站是哪个"),
    22: ("西丽哪里能健身", "西丽有哪些健身房", "西丽校内有哪些健身房", "Where are the gyms on campus?"),
    28: ("西丽哪里能自习", "Where can I study on campus?"),
    29: ("西丽哪里能通宵自习", "哪里能通宵自习", "Where can I study overnight?"),
    31: ("打印机在哪", "哪里能打印", "在哪里打印", "Where can I print?"),
}


def guide_answer(document, query, english=False):
    if not FAQ.is_file() or not document.filename.lower().endswith(".html"):
        return None
    q = canonical(query)
    rows = json.loads(FAQ.read_text(encoding="utf-8"))
    matched = [r for r in rows if q in {
        canonical(v) for v in (r["zh"], r["en"], *_VARIANTS.get(r["id"], ()))
    }]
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
    if not english and row["supplement"] and row["id"] != 39:
        body += "\n\n" + row["source"] + " · " + row["supplement"]
    sources = tuple(SourceChunk(index[k].text, document.filename,
                                index[k].pages, index[k].locations) for k in row["entries"])
    return AnswerResult(body, "guide", sources=sources, retrieval_query=query,
                        reason_code="matched_guide_note")
