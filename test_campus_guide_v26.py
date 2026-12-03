import json
import unittest
from unittest.mock import Mock

from campus_guide import load_campus_skill
from campus_knowledge import GUIDE_PATH, campus_source_details, load_entries
from campus_mcp import call_tool
from documents import read_document
from rag_core import answer_document, retrieve_document


class CampusGuideV26Tests(unittest.TestCase):
    def test_gym_query_retrieves_complete_verified_entry(self):
        entries = load_entries()
        self.assertEqual(len([e for e in entries if e.entry_id.startswith("XC-")]), 57)
        doc = read_document(GUIDE_PATH.read_bytes(), GUIDE_PATH.name)
        result = retrieve_document(doc, "哪里能健身")
        self.assertEqual(result[0].locations, ("XC-SPORT-001",))
        self.assertIn("3 栋", result[0].text)
        self.assertIn("5 栋", result[0].text)
        self.assertIn("7B", result[0].text)
        self.assertIn("转述推测", result[0].text)
        title, origin, date = campus_source_details(result[0].text)
        self.assertIn("健身房", title)
        self.assertIn("深圳大学城国际校区信息汇总", origin)
        self.assertIn("住户", origin)
        self.assertIn("10:00–12:00", result[0].text)
        self.assertIn("与官方分段时刻冲突", result[0].text)
        self.assertEqual(date, "2026-12-03")
        tool = json.loads(call_tool("search_campus", {"query": "哪里能健身"})["content"][0]["text"])
        self.assertEqual(tool["entries"][0]["entry_id"], "XC-SPORT-001")

    def test_complete_local_evidence_can_answer_in_one_model_call(self):
        doc = read_document(GUIDE_PATH.read_bytes(), GUIDE_PATH.name)
        evidence, guidance = load_campus_skill()
        quote = "7B 楼下：健身房，已开放"
        caller = Mock(return_value=json.dumps({
            "action": "answer", "answerable": True, "claims": [
                {"text": "7B 楼下健身房已开放。", "source_id": 1, "quote": quote}
            ]
        }, ensure_ascii=False))
        search = Mock()
        result = answer_document(doc, "哪里能健身", model_call=caller, agentic=True,
                                 evidence_guidance=evidence, answer_guidance=guidance,
                                 web_search=search, fast_answer=True)
        self.assertEqual(result.status, "answered")
        self.assertEqual(result.sources[0].locations, ("XC-SPORT-001",))
        caller.assert_called_once()
        search.assert_not_called()

    def test_official_new_topics_are_retrievable(self):
        doc = read_document(GUIDE_PATH.read_bytes(), GUIDE_PATH.name)
        cases = {
            "西区食堂几点开": ("XC-FOOD-001", "17:30–19:30"),
            "图书馆几点关门": ("XC-STUDY-001", "7:30–22:00"),
            "医务室几点开": ("XC-HEALTH-001", "4 栋 102 室"),
            "校车怎么预约": ("XC-SHUTTLE-004", "大学统一身份认证"),
            "6A打印多少钱": ("XC-PRINT-002", "0.85 元"),
            "成绩单打印": ("XC-PRINT-003", "研究生在读证明"),
            "音悦角": ("XC-SPACE-003", "6B 404"),
            "心理咨询": ("XC-HEALTH-006", "counsellingxi@cuhk.edu.cn"),
            "西校区食堂优惠": ("XC-CARD-002", "30%"),
            "居住登记": ("XC-DORM-012", "深圳公安"),
            "临时入校": ("XC-DORM-011", "入城登记"),
            "校区办公室电话": ("XC-FIX-003", "0755-23519310"),
        }
        for query, (entry_id, expected) in cases.items():
            with self.subTest(query=query):
                result = retrieve_document(doc, query)[0]
                self.assertEqual(result.locations, (entry_id,))
                self.assertIn(expected, result.text)
                payload = json.loads(call_tool("search_campus", {"query": query})["content"][0]["text"])
                self.assertEqual(payload["entries"][0]["entry_id"], entry_id)

    def test_shuttle_and_gym_conflicts_are_labelled(self):
        entries = {e.entry_id: e.text for e in load_entries()}
        self.assertIn("21:40 → 22:30 → 22:35", entries["XC-SHUTTLE-001"])
        self.assertIn("疑有时间异常", entries["XC-SHUTTLE-003"])
        self.assertIn("不要将 9:00–22:00", entries["XC-SPORT-001"])
