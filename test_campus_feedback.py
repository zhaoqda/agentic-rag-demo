import unittest
from campus_feedback import feedback_rows
from conversation import Turn
from documents import SourceChunk
from grounding import AnswerResult
from maintenance import queue


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        src = SourceChunk("private evidence", "file", locations=("XC-SPORT-001", "private"))
        self.turn = Turn("private question", AnswerResult("private answer", "answered", (src,)), "mode")

    def test_export_text_requires_opt_in(self):
        rows = list(feedback_rows([self.turn], {1: "wrong"}))
        self.assertNotIn("private", str(rows))
        self.assertEqual(rows[0]["cited_ids"], ["XC-SPORT-001"])
        self.assertIn("question", next(feedback_rows([self.turn], {1: "wrong"}, True)))

    def test_flags_go_to_private_review_without_writing(self):
        turns = [self.turn] * 4
        ratings = {1: "wrong", 2: "wrong", 3: "useful", 4: "stale"}
        tasks = queue(turns, [], set(), False, ratings)
        self.assertEqual([(t.feedback, t.count) for t in tasks], [("wrong", 2), ("stale", 1)])
        self.assertEqual(queue(turns, [], {t.key for t in tasks}, False, ratings), [])
        self.assertEqual(queue(turns, [], set(), False), [])
