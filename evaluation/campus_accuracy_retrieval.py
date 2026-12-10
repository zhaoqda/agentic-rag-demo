"""Reproducible development-set comparison of first-pass campus retrieval coverage.

No model/API calls; this measures all expected evidence IDs retrieved, not answer accuracy.
The questions were developed against the known guide and are not an independent test set.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from campus_sources import assemble
from documents import read_document
from rag_core import retrieve_document

CASES = [
    ("健身房几点开", ["XC-SPORT-001"]),
    ("图书馆几点关门", ["XC-STUDY-001"]),
    ("学校医务室在哪里", ["XC-HEALTH-001"]),
    ("工作日西丽到龙岗校车怎么预约", ["XC-SHUTTLE-002", "XC-SHUTTLE-004"]),
    ("工作日龙岗到西丽和反方向最晚校车", ["XC-SHUTTLE-001", "XC-SHUTTLE-002"]),
    ("打印成绩单以及普通A4打印收费", ["XC-PRINT-002", "XC-PRINT-003"]),
    ("东区西区食堂几点开怎么付钱", ["XC-FOOD-001", "XC-FOOD-006"]),
    ("西丽的健身房和校区附近健身房", ["XC-SPORT-001", "SZ-SPORT-001", "SZ-SPORT-002"]),
    ("访客怎么临时入校以及住宿区访客要求", ["XC-DORM-007", "XC-DORM-011"]),
    ("宿舍热水坏了怎么报修", ["XC-DORM-004", "XC-FIX-001", "XC-FIX-002"]),
    ("食堂在哪充值一卡通以及优惠", ["XC-CARD-001", "XC-CARD-002"]),
    ("到校区的地铁和接驳巴士", ["XC-TRAFFIC-001", "XC-TRAFFIC-004"]),
    ("西区食堂几点开", ["XC-FOOD-001"]),
    ("怎么取快递", ["XC-EXPRESS-001"]),
    ("6B音悦角", ["XC-SPACE-003"]),
    ("心理咨询", ["XC-HEALTH-006"]),
    ("居住登记", ["XC-DORM-012"]),
    ("洗衣房", ["XC-LAUNDRY-001"]),
    ("图书馆和研讨空间", ["XC-STUDY-001", "XC-SPACE-002"]),
    ("校区办公室电话和报修", ["XC-FIX-003", "XC-FIX-001"]),
    ("工作日和节假日校车从西丽到龙岗怎么预约", ["XC-SHUTTLE-002", "XC-SHUTTLE-003", "XC-SHUTTLE-004"]),
    ("食堂营业时间、电子一卡通优惠以及充值", ["XC-FOOD-001", "XC-CARD-001", "XC-CARD-002"]),
    ("东区和西区食堂分别有哪些档口和几点营业", ["XC-FOOD-001", "XC-FOOD-003", "XC-FOOD-004"]),
    ("西丽哪里能健身打球和自习", ["XC-SPORT-001", "XC-SPORT-002", "XC-STUDY-001"]),
    ("西丽校区的健身房开门时间及附近的健身房和球场", ["XC-SPORT-001", "SZ-SPORT-001", "SZ-SPORT-002", "XC-SPORT-002"]),
    ("在哪里打印成绩单，在哪里做普通的复印，有没有自助云打印", ["XC-PRINT-001", "XC-PRINT-002", "XC-PRINT-003"]),
    ("校车怎么坐？周末和工作日都有吗，预约怎么弄", ["XC-SHUTTLE-001", "XC-SHUTTLE-002", "XC-SHUTTLE-003", "XC-SHUTTLE-004"]),
    ("谁知道西丽有没有心理咨询、医务室、或者附近大医院", ["XC-HEALTH-001", "XC-HEALTH-004", "XC-HEALTH-006"]),
]


def evaluate():
    html, _ = assemble()
    document = read_document(html, "guide.html")
    rows = []
    for question, expected in CASES:
        results = {}
        for limit in (3, 6):
            ids = [location for source in retrieve_document(document, question, source_limit=limit)
                   for location in source.locations]
            results[str(limit)] = {"retrieved_ids": ids, "missing_ids": sorted(set(expected) - set(ids))}
        rows.append({"question": question, "expected_ids": expected, "results": results})
    return {"cases": rows, "full_evidence_coverage": {str(limit): sum(
        not row["results"][str(limit)]["missing_ids"] for row in rows) for limit in (3, 6)},
        "total": len(rows), "metric": "first-pass full expected entry coverage, development set"}


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
