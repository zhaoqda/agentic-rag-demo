"""Regression checks for guide-only UX, privacy and numerical grounding."""
from datetime import datetime
import json
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

from campus_faq import FAQ, reading_note
from campus_quick import ACTIONS, departures, excerpt, next_departure, local_result, periods, steps
from campus_sources import assemble
from claim_checks import unsupported_explicit_facts
from documents import read_document, text_document
from evaluation.xili_scenarios import CASES
from rag_core import answer_document, resolve_question
from web_search import public_query, search_web


class GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read_document(assemble()[0], "guide.html")
        cls.entries = {p.locations[0]:p.text for p in cls.doc.passages}

    def test_health_report_and_age_threshold(self):
        from evaluation.guide_health import audit
        report = audit(datetime(2026, 12, 13).date())
        self.assertFalse(report["errors"])
        self.assertIn("XC-SHUTTLE-003", [item[0] for item in report["conflicts"]])
        self.assertTrue(audit(datetime(2027, 12, 13).date())["review"])

    def test_exact_english_faq_skips_translation_and_still_assesses(self):
        q = json.loads(FAQ.read_text())[4]
        model = Mock(return_value='{"action":"stop"}')
        result = answer_document(self.doc, q["en"], agentic=True, strict_grounding=True,
                                 model_call=model, answer_language="en")
        self.assertEqual([call.args[1] for call in model.call_args_list], ["assess_evidence"])
        self.assertEqual(result.retrieval_steps[0].query, q["zh"])

    def test_explicit_local_mode_blocks_requests_even_with_keys(self):
        with patch.dict(os.environ, {"TENCENT_API_KEY":"test", "TENCENT_API_BASE_URL":"https://example.invalid/v1",
                                     "MODEL_SERVICES_JSON":"", "MODEL_SERVICES_CONFIG":"", "TAVILY_API_KEY":"test"}), patch("requests.post") as post:
            app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py"))).run()
            app.toggle(key="guide_only").set_value(True).run()
            app.chat_input[0].set_value("校车怎么预约").run()
            self.assertFalse(app.exception)
            turn = app.session_state.conversation.turns[0]
            self.assertEqual(turn.result.status, "guide")
            self.assertFalse(turn.call_ids)
            post.assert_not_called()

    def test_timetable_excludes_superseded_and_uncertain_intermediate_times(self):
        for weekend, reverse, expected in [
            (False, False, ["7:30", "12:20", "17:50"]),
            (False, True, ["7:30", "12:20", "17:50", "21:40"]),
            (True, False, ["9:30"]), (True, True, ["21:00"])
        ]:
            actual = departures(self.entries, weekend, reverse)[1]
            self.assertEqual(expected, actual)
        self.assertEqual(departures({}, True, True)[1], [])

    def test_clock_boundaries(self):
        times = ["7:30", "17:50"]
        for h, m, expected in [(7, 29, "7:30"), (7, 30, "17:50"), (17, 50, None), (23, 59, None)]:
            self.assertEqual(next_departure(times, datetime(2026, 12, 13, h, m)), expected)
        self.assertEqual(periods(steps(self.entries["XC-FOOD-001"]))[-1], ("17:30", "19:30"))

    def test_faq_summaries_are_current_and_fail_closed(self):
        for row in json.loads(FAQ.read_text()):
            with self.subTest(faq=row["id"]):
                for lang in (True, False):
                    self.assertTrue(reading_note(row, self.entries, lang))
                    changed = dict(self.entries, **{row["entries"][-1]: "revised"})
                    self.assertFalse(reading_note(row, changed, lang))

    def test_retrieval_regressions(self):
        for question, ids in CASES:
            with self.subTest(query=question):
                hits = local_result(self.doc, question).sources
                self.assertTrue(set(ids.split()) <= {p.locations[0] for p in hits[:3]})

    def test_local_caveats_and_notes_are_visible(self):
        hit = local_result(self.doc, "Is laundry free?").sources[0]
        self.assertIn("收费方式文件未写明", excerpt(hit.text))
        self.assertIn("洗衣和烘干都不另收费", excerpt(hit.text))

    def test_no_model_and_no_history_leak(self):
        with patch.dict(os.environ, {"TENCENT_API_KEY":"", "MODEL_SERVICES_JSON":"", "MODEL_SERVICES_CONFIG":""}), patch("requests.post") as post:
            app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py"))).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.chat_input[0].disabled)
            app.chat_input[0].set_value("洗衣烘干要钱吗").run()
            self.assertFalse(app.exception)
            turns = app.session_state.conversation.turns
            self.assertEqual(turns[0].result.status, "guide")
            self.assertFalse(turns[0].history_allowed)
            model = Mock()
            self.assertEqual(resolve_question("hello", turns, model), "hello")
            model.assert_not_called()
            post.assert_not_called()

    def test_guide_on_provider_error(self):
        with patch.dict(os.environ, {"TENCENT_API_KEY":"test", "TENCENT_API_BASE_URL":"https://example.invalid/v1",
                                      "MODEL_SERVICES_JSON":"", "MODEL_SERVICES_CONFIG":""}), patch("model_services.ModelSession.call", side_effect=RuntimeError("provider private failure")):
            app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py"))).run()
            app.chat_input[0].set_value("7C洗衣房的洗衣机是什么品牌").run()
            self.assertFalse(app.exception)
            result = app.session_state.conversation.turns[0].result
            self.assertEqual(result.reason_code, "service_fallback")
            self.assertNotIn("private failure", result.answer)

    def test_action_panels(self):
        with patch("requests.post") as post:
            for key, *_ in ACTIONS:
                with self.subTest(action=key):
                    app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py"))).run()
                    app.button(key="quick_" + key).click().run()
                    self.assertFalse(app.exception)
                    self.assertTrue(any("查看来源" in item.label for item in app.expander))
            post.assert_not_called()


class GuardTests(unittest.TestCase):
    def test_private_search_is_not_dispatched(self):
        for text in ("学号 12345", "138 0000 0000", "7B-1234", "admin@example.com", "Ｒｏｏｍ ８０２"):
            self.assertFalse(public_query(text))
            with patch("web_search.requests.post") as send, self.assertRaises(RuntimeError):
                search_web(text)
            send.assert_not_called()
        self.assertTrue(public_query("深圳西丽校区 7B 健身房 19:00"))
        search = Mock()
        model = Mock(return_value=json.dumps({"action":"web_search","query":"room 802"}))
        result = answer_document(text_document("西丽宿舍"), "西丽宿舍", model_call=model, agentic=True, web_search=search)
        self.assertEqual(result.reason_code, "private_query")
        search.assert_not_called()
        self.assertNotIn("802", repr(result))

    def test_quantities_and_floor_grounding(self):
        for claim, quote in [("5 楼打印", "2 楼和 6 楼可打印"), ("允许 2200W", "允许 1200 瓦"),
                             ("A4 costs 0.5 yuan", "A4 0.1 元"), ("7B 栋健身房", "7C 栋"),
                             ("7B 19:00", "7B 18:00")]:
            self.assertTrue(any(unsupported_explicit_facts(claim, quote).values()))
        for claim, quote in [("2.5 kW", "2500瓦"), ("CNY 0.10", "每页 0.1 元"),
                             ("2nd floor, 7pm", "二楼 19:00")]:
            self.assertFalse(any(unsupported_explicit_facts(claim, quote).values()))
