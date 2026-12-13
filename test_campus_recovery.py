"""Replay drafts against real guide excerpts and inspect the reviewed claims."""
from unittest import TestCase
from unittest.mock import Mock
import json

from campus_precision import guide_answer
from campus_sources import assemble
from campus_answer_view import answer_html
from documents import read_document
from grounding import validate_answer, recover_details
from rag_core import answer_document, retrieve_document


def draft(*claims):
    return json.dumps({"answerable": True, "action": "answer", "claims": [
        dict(text=text, quote=quote, source_id=n) for text, quote, n in claims
    ]}, ensure_ascii=False)


def passed(*ids):
    return json.dumps({"complete": True, "issues": [], "verified": [
        dict(claim_id=i, source_id=n) for i, n in enumerate(ids, 1)
    ]})


class RecoveryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read_document(assemble()[0], "campus.html")
        cls.query = "食堂有什么好吃的"
        cls.sources = retrieve_document(cls.doc, cls.query, source_limit=6)
        cls.n = next(i for i, s in enumerate(cls.sources, 1) if "XC-FOOD-005" in s.locations)
        cls.quote = "成都味道重庆小面 8"
        cls.wrong = ("可以试试成都味道的重庆小面，88 元。", cls.quote, cls.n)
        cls.good = ("可以试试古法干蒸。", "古法干蒸有免费米饭和例汤", cls.n)

    def test_short_questions_use_attributed_notes(self):
        for q, expected in [
            ("食堂有什么好吃的？", "重庆小面"), ("What's good at the canteen?", "Chongqing"),
            ("洗衣烘干要钱吗", "不另收费"), ("Is laundry free?", "Residents report no extra charge"),
            ("宿舍热水全天都有吗？", "全天供应热水"),
        ]:
            result = guide_answer(self.doc, q, q.isascii())
            self.assertIn(expected, result.answer)
            self.assertNotIn("尚未核实", result.answer)
            self.assertNotIn("xa-aside", answer_html(result, q.isascii()))
        for q in ["食堂有什么好吃的，限 10 元", "龙岗食堂有什么好吃的", "洗衣机免费是校方规定吗"]:
            self.assertIsNone(guide_answer(self.doc, q))

    def test_prices_dropped_only_for_optional_dining_detail(self):
        payload = draft(self.wrong)
        self.assertEqual(validate_answer(payload, self.sources, self.query, strict_grounding=True).reason_code,
                         "unsupported_explicit_fact")
        r = recover_details(payload, self.sources, self.query, language="zh", review=False)
        self.assertIn("重庆小面", r.answer)
        self.assertNotIn("88", r.answer)
        self.assertEqual(r.claim_evidence[0].quote, self.quote)
        original = draft(("可以试试成都味道的重庆小面，8 元。", self.quote, self.n))
        trimmed = recover_details(original, self.sources, self.query, language="zh", review=False)
        self.assertIn("重庆小面", trimmed.answer)
        self.assertNotIn("8 元", trimmed.answer)
        for q in ("重庆小面多少钱", "8 元以内推荐什么", "How much does it cost?"):
            self.assertIsNone(recover_details(payload, self.sources, q, language="zh", review=True))
        bad = draft(("可以试试牛排，99 元。", self.quote, self.n))
        self.assertIsNone(recover_details(bad, self.sources, self.query, language="zh", review=True))

    def test_combined_draft_gets_checked_after_removing_price(self):
        model = Mock(side_effect=[draft(self.wrong, self.good), passed(self.n, self.n)])
        result = answer_document(self.doc, self.query, source_limit=6, model_call=model, agentic=True,
                                 fast_answer=True, strict_grounding=True, review_conditions=True,
                                 answer_guidance="校园")
        self.assertEqual([c.args[1] for c in model.call_args_list], ["assess_evidence","review"])
        self.assertEqual(result.review_status, "passed")
        self.assertIn("古法干蒸", result.answer)
        self.assertIn("重庆小面", result.answer)
        self.assertNotIn("88 元", result.answer)
        self.assertNotIn("88 元", model.call_args.args[0])
        self.assertEqual(result.answer.count("[来源1]"), 2)

    def test_dropping_whole_fact_needs_review_and_compacts_citations(self):
        payload = draft(("小面在 99 栋。", self.quote, self.n), self.good)
        self.assertIsNone(recover_details(payload, self.sources, self.query, language="zh", review=False))
        model = Mock(side_effect=[payload, passed(self.n)])
        result = answer_document(self.doc, self.query, source_limit=6, model_call=model,
                                 strict_grounding=True, review_conditions=True)
        self.assertEqual(result.answer, "可以试试古法干蒸。 [来源1]")
        self.assertEqual(result.sources, (self.sources[self.n-1],))
        self.assertEqual(result.claim_evidence[0].source_id, self.n)
        self.assertEqual(result.review_status, "passed")
        malformed = draft(("无依据", "引用不在原文里", self.n), self.good)
        self.assertIsNone(recover_details(malformed, self.sources, self.query, language="zh", review=True))

    def test_attributed_observation_is_not_a_blanket_policy(self):
        q = "洗衣房收费吗"
        sources = guide_answer(self.doc, q).sources
        for text, quote, status in [
            ("按住户记录，洗衣和烘干都不另收费。", "洗衣和烘干都不另收费。", "answered"),
            ("按住户记录，洗衣和烘干都不另收费。", "洗衣房收费方式文件未写明", "unverified"),
            ("按住户记录，全校一律免费。", "洗衣和烘干都不另收费。", "unverified"),
        ]:
            result = validate_answer(draft((text, quote, 1)), sources, q, strict_grounding=True)
            self.assertEqual(status, result.status)
