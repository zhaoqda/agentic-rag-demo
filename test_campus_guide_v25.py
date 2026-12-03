import json
import unittest
from unittest.mock import Mock

from campus_guide import load_campus_skill
from campus_knowledge import GUIDE_PATH, campus_source_details, load_entries
from campus_mcp import call_tool
from documents import read_document
from rag_core import answer_document, retrieve_document


class CampusGuideV25Tests(unittest.TestCase):
    def test_gym_query_retrieves_complete_verified_entry(self):
        entries = load_entries()
        self.assertEqual(len([e for e in entries if e.entry_id.startswith("XC-")]), 46)
        doc = read_document(GUIDE_PATH.read_bytes(), GUIDE_PATH.name)
        result = retrieve_document(doc, "哪里能健身")
        self.assertEqual(result[0].locations, ("XC-SPORT-001",))
        self.assertIn("3 栋", result[0].text)
        self.assertIn("5 栋", result[0].text)
        self.assertIn("7B", result[0].text)
        self.assertIn("转述推测", result[0].text)
        title, origin, date = campus_source_details(result[0].text)
        self.assertIn("健身房", title)
        self.assertIn("住户", origin)
        self.assertEqual(date, "2026-12-02")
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
