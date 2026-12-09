import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from campus_knowledge import GUIDE_PATH, parse_guide
from campus_sources import assemble, review_id
from conversation import Turn
from documents import read_document
from grounding import AnswerResult
from maintenance import evidence_for, propose, queue, reviewed_html
from rag_core import retrieve_document


class CampusUpdateTests(unittest.TestCase):
    def test_compares_separate_sources_only_for_same_field(self):
        with TemporaryDirectory() as tmp:
            guide = Path(tmp) / "guide.html"
            guide.write_text('<main><article data-entry-id="AB-01">Study rooms</article></main>')
            folder = guide.parent / "sources"
            folder.mkdir()
            for kind, value in [("resident", "09:00"), ("official", "10:00")]:
                (folder / f"{kind}.json").write_text(json.dumps({
                    "kind": kind, "checked": "2026-12-01", "source": kind,
                    "facts": [{"entry": "AB-01", "field": "Opens", "zh": "开放", "value": value}]
                }))
            (folder / "notice.txt").write_text("The print shop moved to Birch Hall.")
            data, checks = assemble(guide)
            self.assertTrue(checks[0].conflict)
            self.assertEqual(checks[0].rows[0]["kind"], "official")
            match = retrieve_document(read_document(data, "guide.html"), "Birch Hall")[0]
            self.assertIn("notice.txt", match.text)
            path = folder / "resident.json"
            path.write_text(path.read_text().replace("09:00", "10:00"))
            self.assertFalse(assemble(guide)[1][0].conflict)
            path.unlink()
            self.assertEqual(assemble(guide)[1], [])

    def test_shared_schedule_keeps_every_official_location(self):
        data, checks = assemble()
        gyms = {c.field: c for c in checks if c.entry == "XC-SPORT-001"}
        first = gyms["Building 3 · Gym hours"]
        other = gyms["Building 7B · Gym hours"]
        self.assertTrue(first.conflict)
        self.assertEqual([r["kind"] for r in other.rows], ["official"])
        self.assertEqual(first.rows[0]["value"], other.rows[0]["value"])
        self.assertFalse(other.conflict)
        self.assertNotIn(other.key, {task.key for task in queue([], checks, set(), True)})
        self.assertNotIn("Building 3B", data.decode())

    def test_queue_aggregates_gaps_and_skips_service_errors(self):
        def turn(q, status):
            return Turn(q, AnswerResult("", status), "RAG")
        turns = [turn("Laundry?", "no_match"), turn("laundry", "insufficient"), turn("WiFi", "error")]
        tasks = queue(turns, [], set(), True)
        self.assertEqual([task.count for task in tasks], [2])
        self.assertEqual(queue(turns, [], {tasks[0].key}, True), [])

    def test_draft_needs_real_quotes_and_both_sides(self):
        data, checks = assemble()
        task = queue([], checks, set(), True)[0]
        evidence = evidence_for(task, read_document(data, "guide.html"))
        refs = [{"id": i, "quote": row.text} for i, row in enumerate(evidence, 1)]
        def draft(selected):
            return propose(task, evidence, lambda p: json.dumps({
                "action": "draft", "note": "Check both records.", "evidence": selected
            }), True)
        for bad in [refs[:1], [*refs[:1], {"id": 2, "quote": "fabricated"}]]:
            with self.assertRaises(ValueError):
                draft(bad)
        note, citations = draft(refs)
        item = reviewed_html(task, task.title, note + " <script>", citations)
        self.assertNotIn("<script>", item)
        updated, _ = assemble(updates=[item])
        parent = next(e for e in parse_guide(updated.decode()) if e.entry_id == task.check.entry)
        self.assertIn(review_id(task.key), parent.text)
        self.assertEqual(assemble()[0], data)

    def test_approval_is_local_and_preserves_history(self):
        path = str(Path(__file__).with_name("xili_app.py"))
        original = GUIDE_PATH.read_bytes()
        with patch.dict(os.environ, {"TENCENT_API_KEY": "", "MODEL_SERVICES_JSON": ""}):
            app = AppTest.from_file(path, default_timeout=10).run()
            app.button(key="campus_language_button").click().run()
            app.text_area[0].set_value("Check the student booking portal.").run()
            next(b for b in app.button if b.label == "Approve and retest").click().run()
            self.assertFalse(app.exception)
            self.assertIn("Check the student booking portal.", app.session_state.conversation.document.text)
            other = AppTest.from_file(path, default_timeout=10).run()
            self.assertNotIn("Check the student booking portal.", other.session_state.conversation.document.text)
            self.assertEqual(GUIDE_PATH.read_bytes(), original)

    def test_agent_can_request_one_search_then_verify_web_excerpt(self):
        from maintenance import Task, investigate
        from documents import SourceChunk
        from unittest.mock import Mock
        search = Mock(return_value=[SourceChunk("The new study room is in Hall C.", "notice",
                                                url="https://example.org/notice")])
        model = Mock(side_effect=['{"action":"search"}', json.dumps({
            "action": "draft", "note": "Study in Hall C.",
            "evidence": [{"id": 2, "quote": "study room is in Hall C"}]
        })])
        draft = investigate(Task("ab", "Study room", 2, "study room"),
                            [SourceChunk("Room relocated", "guide")], model, True, search)
        search.assert_called_once_with()
        self.assertIn("https://example.org/notice", draft[1][0])
        self.assertEqual(model.call_count, 2)
