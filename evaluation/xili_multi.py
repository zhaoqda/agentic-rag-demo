"""Offline fixed follow-ups. This does not measure autonomous query planning."""
import json
from pathlib import Path
from unittest.mock import Mock

from campus_sources import assemble
from documents import read_document
from evaluation.campus_accuracy_retrieval import evaluate
from rag_core import answer_document

PROBES = {
    5: "宿舍门禁 归宿时间 晚归报备",
    11: "西丽龙岗 校际车 上车地点 预约",
    20: "羽毛球场 体育馆 场地",
}


def run():
    questions = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
    report = evaluate(questions)
    document = read_document(assemble()[0], "guide.html")
    replay = []
    for number, followup in PROBES.items():
        question, target = questions[number-1]
        caller = Mock(side_effect=[json.dumps({"action":"search", "query":followup}), '{"action":"stop"}'])
        result = answer_document(document, question, source_limit=6, campus_checks=(),
                                 model_call=caller, agentic=True)
        initial = report["cases"][number-1]["results"]["6"]["retrieved_ids"]
        final = [s.locations[0] for s in result.retrieved_sources]
        replay.append(dict(number=number, query=followup, target=target, first=initial, final=final,
                           recovered=sorted(set(target).intersection(final)-set(initial)),
                           displaced=sorted(set(target).intersection(initial)-set(final))))
    return {"coverage":report["full_evidence_coverage"], "total":report["total"], "replay":replay}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
