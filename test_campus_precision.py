"""Tests on public campus entries and synthetic drafts, without model calls."""
from dataclasses import replace
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from campus_faq import FAQ, reading_note
from campus_precision import guide_answer
from campus_sources import assemble
from documents import SourceChunk, read_document
from grounding import validate_answer
from streamlit.testing.v1 import AppTest


class CampusPrecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read_document(assemble()[0], "campus.html")
        cls.rows = json.loads(FAQ.read_text(encoding="utf-8"))
        cls.entries = {p.locations[0]: p.text for p in cls.doc.passages}

    def test_both_languages_keep_all_references(self):
        for row in self.rows:
            for locale in ("zh", "en"):
                with self.subTest(question=row[locale]):
                    result = guide_answer(self.doc, row[locale], locale == "en")
                    self.assertEqual(result.reason_code, "matched_guide_note")
                    self.assertIn(row["summary_en" if locale == "en" else "guide_summary"], result.answer)
                    self.assertEqual([s.locations[0] for s in result.sources], row["entries"])

    def test_no_fuzzy_substitution_or_stale_summary(self):
        for q in ("龙岗洗衣房收费吗", "洗衣房收费吗，在哪里交", "Is laundry free at Longgang?", "7B周末也免费吗"):
            self.assertIsNone(guide_answer(self.doc, q))
        row = self.rows[4]
        self.assertFalse(reading_note(dict(row, summary_en="Always free"), self.entries, True))
        revised = replace(self.doc, passages=tuple(
            replace(p, text=p.text + " Revised") if p.locations[0] in row["entries"] else p
            for p in self.doc.passages))
        self.assertIsNone(guide_answer(revised, "Is laundry free?", True))

    def test_qualified_results(self):
        for q, positive, negative in [
            ("洗衣烘干收费吗", "未核实", "一律免费"),
            ("电费有免费额度吗", "额度内免费", "水电全免"),
            ("宿舍可以用电热壶吗", "禁用", "2200W"),
            ("哪里能通宵自习", "一楼", "整栋通宵"),
            ("Where can I print?", "floor", "floor 5"),
            ("Is laundry free?", "does not confirm", "always free"),
        ]:
            result = guide_answer(self.doc, q, q.isascii())
            self.assertIn(positive, result.answer)
            self.assertNotIn(negative, result.answer)

    def checked(self, key, text):
        full = self.entries[key]
        quote = full.partition("answer_steps")[2].partition("\nsource")[0].strip()
        raw = json.dumps({"answerable": True, "claims": [{"text": text, "quote": quote, "source_id": 1}]})
        source = SourceChunk(full, "campus.html", locations=(key,))
        return validate_answer(raw, [source], "show details", strict_grounding=True)

    def test_wrong_relationships_despite_matching_numbers(self):
        for key, claim in [
            ("XC-SPORT-001", "7B 健身房 09:00–22:00 开放。"),
            ("XC-SPORT-001", "Building 3 is open 10:00–22:00."),
            ("XC-SPORT-001", "5 栋健身房已获官方确认。"),
            ("XC-STUDY-001", "整座图书馆 24 小时开放。"),
            ("XC-LAUNDRY-001", "Laundry is free."),
            ("XC-SHUTTLE-003", "西丽到龙岗 21:00 始发。"),
            ("XC-SHUTTLE-003", "西丽到龙岗 6D 到站为 10:20。"),
            ("XC-FOOD-001", "Lunch runs from 07:00 to 19:30."),
        ]:
            with self.subTest(claim=claim):
                self.assertEqual(self.checked(key, claim).reason_code, "scope_mismatch")

    def test_supported_claims_remain_available(self):
        for key, claim in [
            ("XC-SPORT-001", "7B 的上午时段为 10:00–12:00。"),
            ("XC-SPORT-001", "Building 5 hours are resident reports only."),
            ("XC-STUDY-001", "图书馆一楼 24 小时开放。"),
            ("XC-SHUTTLE-003", "龙岗到西丽 21:00 始发。"),
            ("XC-FOOD-001", "Lunch runs from 11:00 to 13:00."),
        ]:
            with self.subTest(claim=claim):
                self.assertEqual(self.checked(key, claim).status, "answered")

    def test_home_question_uses_no_external_request(self):
        with patch("requests.post") as send:
            app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py")), default_timeout=10).run()
            app.chat_input[0].set_value("洗衣烘干收费吗？").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state.conversation.turns[-1].result.reason_code, "matched_guide_note")
            send.assert_not_called()
