"""Reproducible development-set comparison of first-pass campus retrieval coverage.

No model/API calls; this measures all expected evidence IDs retrieved, not answer accuracy.
The questions were developed against the known guide and are not an independent test set.
"""
import argparse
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


def evaluate(cases=None):
    html, _ = assemble()
    document = read_document(html, "guide.html")
    rows = []
    valid = {loc for passage in document.passages for loc in passage.locations}
    items = CASES if cases is None else cases
    if not items:
        raise ValueError("Provide at least one retrieval case")
    for question, expected in items:
        if not isinstance(expected, list) or not expected or not set(expected) <= valid:
            raise ValueError("Expected IDs must be a nonempty list of guide entry IDs")
        results = {}
        for limit in (3, 6):
            ids = [location for source in retrieve_document(document, question, source_limit=limit)
                   for location in source.locations]
            results[str(limit)] = {"retrieved_ids": ids, "missing_ids": sorted(set(expected) - set(ids))}
        rows.append({"question": question, "expected_ids": expected, "results": results})
    return {"cases": rows, "full_evidence_coverage": {str(limit): sum(
        not row["results"][str(limit)]["missing_ids"] for row in rows) for limit in (3, 6)},
        "total": len(rows), "metric": "first-pass full expected entry coverage",
        "dataset": "guide-derived development" if cases is None else "external"}


def score_reviews(rows):
    """Score human judgments, grouped by model. User ratings are not gold labels."""
    import math
    if not rows:
        raise ValueError("Provide at least one reviewed output")
    groups = {}
    for row in rows:
        counts = [row[k] for k in ("claims", "correct", "supported", "required", "covered")]
        claims, correct, supported, required, covered = counts
        status = row["status"]
        seconds = row["seconds"]
        if (status not in {"answered", "abstained", "error"}
                or type(row["answerable"]) is not bool
                or any(type(x) is not int or x < 0 for x in counts)
                or max(correct, supported) > claims or covered > required
                or (status == "answered") != bool(claims)
                or (status != "answered" and covered)
                or bool(required) != row["answerable"]
                or type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0):
            raise ValueError("Inconsistent human review")
        groups.setdefault(row["model"], []).append(row)

    def ratio(num, den):
        return num / den if den else None

    report = {}
    for model, group in groups.items():
        def total(key):
            return sum(r[key] for r in group)
        times = sorted(r["seconds"] for r in group)
        report[model] = {
            "outputs": len(group),
            "claim_precision": ratio(total("correct"), total("claims")),
            "citation_support": ratio(total("supported"), total("claims")),
            "completeness": ratio(total("covered"), total("required")),
            "correct_abstentions": sum(not r["answerable"] and r["status"] == "abstained" for r in group),
            "excess_abstentions": sum(r["answerable"] and r["status"] == "abstained" for r in group),
            "answered_without_evidence": sum(not r["answerable"] and r["status"] == "answered" for r in group),
            "errors": sum(r["status"] == "error" for r in group),
            "p50_seconds": times[math.ceil(.50 * len(times)) - 1],
            "p95_seconds": times[math.ceil(.95 * len(times)) - 1],
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dataset", type=Path, help="Local JSON array with question and expected_ids")
    group.add_argument("--reviews", type=Path, help="Local JSON array of human-scored outputs")
    args = parser.parse_args()
    if args.reviews:
        report = score_reviews(json.loads(args.reviews.read_text(encoding="utf-8")))
    elif args.dataset:
        rows = json.loads(args.dataset.read_text(encoding="utf-8"))
        report = evaluate([(r["question"], r["expected_ids"]) for r in rows])
    else:
        report = evaluate()
    print(json.dumps(report, ensure_ascii=False, indent=2))
