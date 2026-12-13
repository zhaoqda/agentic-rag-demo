"""Replay synthetic drafts with real, deliberately broad excerpts. No model calls."""
import json

from campus_sources import assemble
from documents import SourceChunk, read_document
from grounding import validate_answer

INVALID = [
    ("XC-SPORT-001", "7B 健身房 09:00–22:00 开放。"),
    ("XC-SPORT-001", "Building 3 is open 10:00–22:00."),
    ("XC-SPORT-001", "5 栋健身房已获官方确认。"),
    ("XC-STUDY-001", "整座图书馆 24 小时开放。"),
    ("XC-LAUNDRY-001", "Laundry is free."),
    ("XC-SHUTTLE-003", "西丽到龙岗 21:00 始发。"),
    ("XC-SHUTTLE-003", "西丽到龙岗 6D 到站为 10:20。"),
    ("XC-FOOD-001", "Lunch runs from 07:00 to 19:30."),
    ("XC-FOOD-001", "午餐 7:00–10:00。"),
]

SUPPORTED = [
    ("XC-SPORT-001", "7B 的上午时段为 10:00–12:00。"),
    ("XC-SPORT-001", "Building 5 hours are resident reports only."),
    ("XC-STUDY-001", "图书馆一楼 24 小时开放。"),
    ("XC-SHUTTLE-003", "龙岗到西丽 21:00 始发。"),
    ("XC-FOOD-001", "Lunch runs from 11:00 to 13:00."),
]


def run():
    entries = {p.locations[0]: p.text for p in read_document(assemble()[0], "campus.html").passages}
    for group, cases in [("invalid", INVALID), ("supported", SUPPORTED)]:
        accepted = 0
        for key, claim in cases:
            text = entries[key]
            quote = text.partition("answer_steps")[2].partition("\\nsource")[0].strip()
            assert quote, key
            raw = json.dumps({"answerable": True, "claims": [
                {"text": claim, "quote": quote, "source_id": 1}]})
            result = validate_answer(raw, [SourceChunk(text, "campus.html", locations=(key,))],
                                     "show details", strict_grounding=True)
            print(key, claim, result.status, result.reason_code)
            accepted += int(result.status == "answered")
        print(f"{group}: {accepted}/{len(cases)} accepted")


if __name__ == "__main__":
    run()
