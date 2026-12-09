import json
import unittest
from unittest.mock import Mock

from documents import text_document
from rag_core import answer_document, retrieve_document, source_fingerprints
from send_preview import PreviewFlow, PreviewRequired


QUESTION = "差旅报销的金额和限制？"
FOLLOWUP = "签字的审批单"
LIMIT = "夜间交通每次最高报销两百元。"
APPROVAL = "须随单提交主管签字的审批单。"
DOCUMENT = text_document(
    f"差旅报销规则：{LIMIT}" + "甲" * 300 + "\n\n"
    + APPROVAL.ljust(400, "乙"),
    "虚构差旅制度.txt",
)


def answer():
    return json.dumps({"answerable": True, "claims": [
        {"text": LIMIT, "source_id": 1, "quote": LIMIT},
        {"text": APPROVAL, "source_id": 2, "quote": APPROVAL},
    ]}, ensure_ascii=False)


class AgenticRagTests(unittest.TestCase):
    def test_followup_recovers_second_passage_and_preserves_citations(self):
        first = retrieve_document(DOCUMENT, QUESTION)
        self.assertEqual(len(first), 1)
        self.assertNotIn(APPROVAL, first[0].text)
        baseline = Mock(return_value='{"answerable":false,"reason_code":"insufficient_evidence"}')
        self.assertEqual(answer_document(DOCUMENT, QUESTION, model_call=baseline).status, "insufficient")
        self.assertEqual(baseline.call_args.args[1], "answer")

        caller = Mock(side_effect=[
            json.dumps({"action": "search", "query": FOLLOWUP}),
            '{"action":"answer"}',
            answer(),
        ])
        result = answer_document(DOCUMENT, QUESTION, model_call=caller, agentic=True)
        self.assertEqual(result.status, "answered")
        self.assertEqual([s.query for s in result.retrieval_steps], [QUESTION, FOLLOWUP])
        self.assertEqual([s.new_hits for s in result.retrieval_steps], [1, 1])
        self.assertIn(APPROVAL + " [来源2]", result.answer)
        self.assertEqual(result.sources[1].locations, ("第 2 段",))
        self.assertEqual([call.args[1] for call in caller.call_args_list],
                         ["assess_evidence", "assess_evidence", "answer"])
        self.assertEqual(caller.call_args.args[2], source_fingerprints(result.sources))

    def test_first_pass_answer_still_rejects_unsupported_citations(self):
        caller = Mock(side_effect=['{"action":"answer"}', answer()])
        result = answer_document(DOCUMENT, FOLLOWUP, model_call=caller, agentic=True)
        self.assertEqual(len(result.retrieval_steps), 1)
        self.assertEqual(result.status, "unverified")
        self.assertEqual(caller.call_count, 2)

    def test_retry_budget_stops_before_another_search_or_answer_call(self):
        caller = Mock(side_effect=[json.dumps({"action": "search", "query": query})
                                   for query in (FOLLOWUP, "签字", "限制金额")])
        result = answer_document(DOCUMENT, QUESTION, model_call=caller, agentic=True)
        self.assertEqual(result.status, "insufficient")
        self.assertEqual(result.reason_code, "budget_exhausted")
        self.assertEqual([step.query for step in result.retrieval_steps], [QUESTION, FOLLOWUP, "签字"])
        self.assertEqual(caller.call_count, 3)

    def test_invalid_or_repeated_plan_never_runs_answer_generation(self):
        cases = [
            ('{"action":"external_search"}', "unverified", "invalid_evidence_plan"),
            ('{"action":"search","query":null}', "unverified", "invalid_evidence_plan"),
            (json.dumps({"action": "search", "query": " " + QUESTION}), "insufficient", "repeated_query"),
            ('{"action":"stop"}', "insufficient", "stop"),
        ]
        for raw, status, reason in cases:
            with self.subTest(reason=reason):
                caller = Mock(return_value=raw)
                result = answer_document(DOCUMENT, QUESTION, model_call=caller, agentic=True)
                self.assertEqual((result.status, result.reason_code), (status, reason))
                self.assertEqual(caller.call_count, 1)

    def test_zero_hits_can_recover_and_each_model_send_requires_preview(self):
        first_query = "完全不匹配的词"
        sender = Mock(side_effect=[
            json.dumps({"action": "search", "query": FOLLOWUP}),
            '{"action":"answer"}',
            '{"answerable":false,"reason_code":"insufficient_evidence"}',
        ])
        flow = PreviewFlow(first_query, ("demo",), 0)

        def ask():
            flow.begin()
            return answer_document(DOCUMENT, first_query, agentic=True,
                                   model_call=lambda prompt, phase, chunks: flow.call(prompt, phase, chunks, sender))

        for index, phase in enumerate(("assess_evidence", "assess_evidence", "answer")):
            with self.assertRaises(PreviewRequired):
                ask()
            self.assertEqual(flow.pending["phase"], phase)
            self.assertEqual(sender.call_count, index)
            flow.approve()
        result = ask()
        self.assertEqual([step.hits for step in result.retrieval_steps], [0, 1])
        self.assertEqual(result.status, "insufficient")
        self.assertEqual(sender.call_count, 3)
