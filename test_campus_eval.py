import unittest

from evaluation.campus_accuracy_retrieval import evaluate, score_reviews


class EvaluationTests(unittest.TestCase):
    def test_external_cases_and_unknown_ids(self):
        self.assertEqual(evaluate([("哪里能健身", ["XC-SPORT-001"])])["full_evidence_coverage"]["6"], 1)
        for ids in ([], ["invented"]):
            with self.assertRaises(ValueError):
                evaluate([("哪里能健身", ids)])

    def test_missing_facts_count_even_for_excessive_refusals(self):
        answer = dict(model="a", status="answered", answerable=True, claims=2,
                      correct=1, supported=2, required=2, covered=1, seconds=2)
        refusal = dict(answer, status="abstained", claims=0, correct=0, supported=0, covered=0)
        other = dict(refusal, model="b", required=0, answerable=False)
        scores = score_reviews([answer, refusal, other])
        self.assertEqual(scores["a"]["claim_precision"], .5)
        self.assertEqual(scores["a"]["completeness"], .25)
        self.assertEqual(scores["a"]["excess_abstentions"], 1)
        self.assertIsNone(scores["b"]["claim_precision"])
        self.assertEqual(scores["b"]["correct_abstentions"], 1)
        with self.assertRaises(ValueError):
            score_reviews([dict(answer, correct=3)])
