"""Check the fixture and offline score denominators without spending quota."""
from unittest import TestCase
from evaluation.xili48 import cases
from evaluation.xili48_report import ROOT, score


class XiliBenchmarkTests(TestCase):
    def test_distinct_tasks_and_challenge_balance(self):
        tasks = cases()
        self.assertEqual([c.number for c in tasks], list(range(1,49)))
        self.assertEqual(len({c.question for c in tasks}), 48)
        self.assertEqual(sum(c.lang=="en" for c in tasks), 16)
        self.assertEqual(sum(c.draft.startswith("!") for c in tasks), 24)
        self.assertEqual(sum(c.expected=="-" for c in tasks), 8)
        for c in tasks:
            self.assertIn(c.draft[0], "+!")
            self.assertEqual(set(c.prompts()), {"answer","review"})
            self.assertIn(c.question, c.prompts()["answer"])
            self.assertIn(c.question, c.prompts()["review"])

    def test_frozen_results(self):
        for result in score(ROOT/"xili48-results.jsonl").values():
            self.assertEqual(sum(result[k] for k in ("usable","withheld","invalid_answer","wrong")), 40)
            self.assertEqual(sum(result[k] for k in ("accepted","caught","missed","false_alarm","invalid_review")), 48)
            self.assertLessEqual(result["hard"], 24)
