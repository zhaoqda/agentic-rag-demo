import json
import re
import unittest
from html import unescape

from campus_answer_view import answer_html, comparison_label
from campus_faq import FAQ
from campus_precision import guide_answer
from campus_sources import assemble
from documents import SourceChunk, read_document
from grounding import AnswerResult, validate_answer


class AnswerViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read_document(assemble()[0], "guide.html")

    def test_all_notes_keep_numbers_and_references(self):
        for row in json.loads(FAQ.read_text(encoding="utf-8")):
            for key in ("zh", "en"):
                with self.subTest(key=key, row=row["id"]):
                    result = guide_answer(self.doc, row[key], key == "en")
                    html = answer_html(result, key == "en")
                    self.assertEqual(html.count("xa-lead"), 1)
                    self.assertEqual(html.count("xa-ref"), len(result.sources))
                    body = html.split('</div>', 1)[1]
                    visible = unescape(re.sub("<[^>]+>", " ", body))
                    self.assertEqual(re.findall(r"\d+", result.answer), re.findall(r"\d+", visible))

    def test_hours_and_meals(self):
        for q in ("7B健身房几点关门", "食堂几点关门", "When is dinner served?", "When are the gyms open?"):
            html = answer_html(guide_answer(self.doc, q, q.isascii()), q.isascii())
            self.assertEqual(html.count('class="xa-slots"'), 1, q)
            self.assertIn("19:30" if "食堂" in q or "dinner" in q else "19:00", html)
        html = answer_html(guide_answer(self.doc, "5栋健身房开放时间"))
        self.assertIn("住户记录", html)

    def test_fee_leads_and_report_remains_separate(self):
        for q, term, resident in (("洗衣烘干收费吗", "不另收费", "住户记录"),
                                  ("Is laundry free?", "no extra charge", "Residents report")):
            html = answer_html(guide_answer(self.doc, q, q.isascii()), q.isascii())
            self.assertLess(html.index(term), html.index("7C"))
            self.assertIn(resident, html)
            self.assertNotIn('xa-aside', html)
            self.assertEqual(html.count(resident), 1)

    def test_generated_keeps_source_order_and_escapes_markup(self):
        quote = "A campus statement."
        sources = [SourceChunk(quote, "guide.html"), SourceChunk(quote, "Web", url="https://example.org")]
        raw = json.dumps({"answerable": True, "claims": [
            {"text": text, "source_id": number, "quote": quote}
            for number, text in [(2, "Open until 22:00."), (1, "Access: <img src=x>"), (2, "Fee: **Check first**")]]})
        result = validate_answer(raw, sources, "gym", citation_language="en")
        html = answer_html(result, True)
        self.assertEqual(html.count(">Web [1]</span>"), 2)
        self.assertIn(">Guide [2]</span>", html)
        self.assertIn('xa-label">Access', html)
        self.assertNotIn("<img", html)
        self.assertIn("&lt;img", html)
        self.assertIn("<strong>Check first</strong>", html)

    def test_single_claim_keeps_qualifier_and_one_citation(self):
        result = AnswerResult("Only floor 1 stays open. Other floors close at 22:00. [Source 1]",
                              "answered", (SourceChunk("text", "guide.html"),))
        html = answer_html(result, True)
        self.assertIn('class="xa-continuation">Other floors', html)
        self.assertEqual(html.count("xa-ref"), 1)
        self.assertLess(html.index("22:00"), html.index("xa-ref"))

    def test_conflict_names_the_affected_building(self):
        checks = [c for c in assemble()[1] if c.entry == "XC-SPORT-001"]
        self.assertIn("3 栋", comparison_label(checks))
        self.assertIn("Building 3", comparison_label(checks, True))
        self.assertNotIn("7B", comparison_label(checks))

    def test_resident_as_passenger_is_not_a_resident_report(self):
        result = AnswerResult("Board here. [Source 1]\n\nFor 7C residents, use 6D. [Source 1]",
                              "answered", (SourceChunk("text", "guide.html"),))
        self.assertNotIn("xa-aside", answer_html(result, True))

    def test_never_present_rejected_draft_as_an_answer(self):
        with self.assertRaises(ValueError):
            answer_html(AnswerResult("no", "unverified", reviewed_answer="hidden"))
