import json
import unittest

from campus_faq import FAQ
from campus_mcp import call_tool
from campus_sources import assemble
from documents import read_document
from rag_core import retrieve_document


class CampusFAQTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(FAQ.read_text(encoding="utf-8"))
        cls.doc = read_document(assemble()[0], "xili.html")

    def test_all_linked_questions_retrieve_their_originals(self):
        self.assertEqual([r["id"] for r in self.rows], list(range(1, 41)))
        for row in self.rows:
            for key in ("zh", "alias", "en"):
                with self.subTest(question=row[key]):
                    hits = retrieve_document(self.doc, row[key], source_limit=6)
                    self.assertEqual([h.locations[0] for h in hits[:len(row["entries"])]], row["entries"])

    def test_paraphrases_and_conflicts(self):
        for question, entry, fact in [
            ("宿舍有没有门禁呀", "XC-DORM-002", "24:00"),
            ("Can I bring a kettle?", "XC-DORM-003", "1200W"),
            ("怎么装床帘", "XC-DORM-001", "全包围"),
            ("学校电费有没有免费额度", "XC-DORM-004", "额度内免费"),
            ("5楼能扫描吗", "XC-PRINT-002", "6 楼"),
            ("想吃宵夜", "XC-LIFE-001", "22:00"),
            ("哪里能卧推", "XC-SPORT-001", "卧推架"),
            ("附近有哪些高分餐厅", "XC-LIFE-002", "携程"),
        ]:
            with self.subTest(question=question):
                hit = retrieve_document(self.doc, question)[0]
                self.assertEqual(hit.locations[0], entry)
                self.assertIn(fact, hit.text)
                self.assertNotIn("FAQ 检索词", hit.text)

    def test_mcp_returns_annotated_evidence_not_review_sheet(self):
        response = call_tool("search_campus", {"query": "床帘怎么买"})
        hit = json.loads(response["content"][0]["text"])["entries"][0]
        self.assertEqual(hit["entry_id"], "XC-DORM-001")
        self.assertIn("全包围", hit["text"])
        self.assertNotIn(self.rows[-1]["guide_summary"], hit["text"])
