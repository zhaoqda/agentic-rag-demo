"""Offline regression cases; never call a live model or a web service."""
import json
import unittest
from unittest.mock import Mock

from claim_checks import explicit_times, explicit_buildings, floors
from documents import SourceChunk, text_document, read_document
from grounding import validate_answer
from rag_core import answer_document, retrieve_document
from campus_sources import assemble

QUOTE = "官方通知：3 栋健身房开放时间 10:00–12:00、15:00–17:00、19:00–22:00。"
SOURCE = SourceChunk(QUOTE, "guide.html")


def draft(text, quote=QUOTE, source_id=1, combined=False):
    return json.dumps({"action": "answer" if combined else None, "answerable": True,
                       "claims": [{"text": text, "quote": quote, "source_id": source_id}]},
                      ensure_ascii=False)


def flag(quote=QUOTE):
    return json.dumps({"complete": False, "issues": [{"source_id": 1, "quote": quote,
                      "reason": "结论的地点或来源类别与原文不符"}]}, ensure_ascii=False)


class AccuracyTests(unittest.TestCase):
    def test_legacy_accepts_real_quote_with_invented_facts_strict_rejects(self):
        for claim in ("4 栋健身房开放时间 10:00–12:00。", "3 栋健身房全天开放至 23:00。",
                      "3 栋健身房 09:00 开门。", "Building 3B opens at 10:00.",
                      "Building 3 opens at 9 AM."):
            with self.subTest(claim=claim):
                raw = draft(claim)
                self.assertEqual(validate_answer(raw, [SOURCE], "健身").status, "answered")
                strict = validate_answer(raw, [SOURCE], "健身", strict_grounding=True)
                self.assertEqual((strict.status, strict.reason_code),
                                 ("unverified", "unsupported_explicit_fact"))

    def test_matches_supported_times_and_buildings_across_languages(self):
        for claim, language in [("三栋健身房 10:00–12:00 开放。", "zh"),
                                ("Building 3 is open from 10 am to noon (12:00).", "en"),
                                ("Building 3 opens at 7 PM.", "en"),
                                ("3栋晚上7点开放。", "zh")]:
            with self.subTest(claim=claim):
                result = validate_answer(draft(claim), [SOURCE], "gym",
                                         citation_language=language, strict_grounding=True)
                self.assertEqual(result.status, "answered")
                self.assertEqual(result.claim_evidence[0].source_id, 1)

    def test_grouped_building_labels_are_individually_checked(self):
        self.assertEqual(explicit_buildings("Buildings 3 and 7B"), {"3", "7B"})
        self.assertEqual(explicit_buildings("3、7B栋"), {"3", "7B"})
        self.assertEqual(explicit_buildings("7B 楼下和3栋"), {"3", "7B"})
        self.assertEqual(explicit_buildings("3B 7pm A4"), {"3B"})
        raw = draft("Buildings 3 and 8B open at 10:00.")
        self.assertEqual(validate_answer(raw, [SOURCE], "gym", strict_grounding=True,
                                         citation_language="en").reason_code, "unsupported_explicit_fact")

    def test_same_location_is_not_a_numeric_label(self):
        self.assertEqual(explicit_buildings("不在同一栋楼，取餐在 7B。"), {"7B"})
        self.assertEqual(explicit_buildings("同一楼栋"), set())
        self.assertEqual(floors("在同一层，均在二楼"), {"2"})
        self.assertEqual(explicit_buildings("一栋和二栋"), {"1", "2"})
        self.assertEqual(floors("一层"), {"1"})
        # A comparison in the evidence must not authorize an invented Building 1.
        q = "两处都在同一栋楼。"
        checked = validate_answer(draft("都在一栋。", q), [SourceChunk(q, "guide.html")],
                                  "在哪栋", strict_grounding=True)
        self.assertEqual(checked.reason_code, "unsupported_explicit_fact")

    def test_two_locations_retain_independent_citations(self):
        quotes = ["西区外卖柜位于 7B。", "西区快递收件点在 7C。"]
        sources = [SourceChunk(q, "guide.html") for q in quotes]
        claims = [{"text": "不在同一栋。西区外卖在 7B。", "source_id": 1, "quote": quotes[0]},
                  {"text": "西区快递在 7C。", "source_id": 2, "quote": quotes[1]}]
        def check():
            return validate_answer(json.dumps({"answerable": True, "claims": claims}),
                                   sources, "取餐和快递在同一栋吗？", strict_grounding=True)
        self.assertEqual([item.source_id for item in check().claim_evidence], [1, 2])
        claims[0]["text"] = "不在同一栋。西区外卖在 7C。"
        self.assertEqual(check().reason_code, "unsupported_explicit_fact")

    def test_direct_quote_required_even_if_full_passage_has_the_value(self):
        raw = draft("3栋 10:00 开门。", "官方通知：3 栋健身房开放时间")
        result = validate_answer(raw, [SOURCE], "健身", strict_grounding=True)
        self.assertEqual(result.reason_code, "unsupported_explicit_fact")

    def test_review_checks_exact_cited_quote_then_repairs_once(self):
        q = "西丽健身房官方时间"
        wrong = draft("住户记录：3栋10:00开放。")
        corrected = draft("官方通知：3栋10:00开放。")
        call = Mock(side_effect=[wrong, flag(), corrected, '{"complete":true,"issues":[],"verified":[{"claim_id":1,"source_id":1}]}'])
        result = answer_document(text_document(QUOTE), q, model_call=call,
                                 strict_grounding=True, review_conditions=True)
        self.assertEqual(result.status, "answered")
        self.assertEqual(result.review_status, "passed")
        self.assertIn("官方通知", result.answer)
        self.assertNotIn("住户记录", result.answer)
        self.assertIn('"claims"', call.call_args_list[1].args[0])
        self.assertIn('"source_id": 1', call.call_args_list[1].args[0])
        self.assertEqual([c.args[1] for c in call.call_args_list],
                         ["answer", "review", "answer", "review"])

    def test_blanket_pass_or_wrong_citation_cannot_release_claims(self):
        for checked in ([], [{"claim_id": 1, "source_id": 2}], [{"claim_id": True, "source_id": 1}]):
            call = Mock(side_effect=[draft("3栋10:00开放。"), json.dumps(
                {"complete": True, "issues": [], "verified": checked})])
            result = answer_document(text_document(QUOTE), "3栋健身房", model_call=call,
                                     strict_grounding=True, review_conditions=True)
            self.assertEqual(result.reason_code, "review_invalid")
            self.assertEqual(result.status, "unverified")

    def test_failed_second_review_never_returns_draft(self):
        wrong = draft("学校确认3栋24小时开放。")
        call = Mock(side_effect=[wrong, flag(), wrong, flag()])
        result = answer_document(text_document(QUOTE), "3栋健身房", model_call=call,
                                 strict_grounding=True, review_conditions=True)
        self.assertEqual(result.status, "unverified")
        self.assertEqual(result.sources, ())
        self.assertNotIn("24小时", result.answer)
        self.assertEqual(call.call_count, 4)

    def test_bad_combined_answer_is_regenerated_then_reviewed(self):
        call = Mock(side_effect=[draft("3栋22:30开放。", combined=True),
                                 draft("3栋19:00开放。"), '{"complete":true,"issues":[],"verified":[{"claim_id":1,"source_id":1}]}'])
        result = answer_document(text_document(QUOTE), "3栋健身房", model_call=call, agentic=True,
                                 strict_grounding=True, fast_answer=True, answer_guidance="校园规则",
                                 review_conditions=True)
        self.assertEqual(result.status, "answered")
        self.assertNotIn("22:30", result.answer)
        self.assertEqual([c.args[1] for c in call.call_args_list], ["assess_evidence", "answer", "review"])

    def test_assembled_retrieval_preserves_competing_official_and_resident_times(self):
        html, _ = assemble()
        doc = read_document(html, "guide.html")
        hits = retrieve_document(doc, "3栋和7B健身房什么时候开门？", source_limit=6)
        gym = next(s for s in hits if "XC-SPORT-001" in s.locations)
        self.assertIn("Building 3", gym.text)
        self.assertIn("Building 7B", gym.text)
        self.assertIn("10:00", gym.text)
        self.assertIn("09:00", gym.text)

if __name__ == "__main__":
    unittest.main()
