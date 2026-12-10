import unittest
from unittest.mock import Mock

from campus_ranking import HybridCampusRetriever, rank_entries, window_owners


class RankingTests(unittest.TestCase):
    def test_fuse_and_map_to_complete_entry_once(self):
        texts = ["library", "reading room " * 80, "sports arena"]
        vector = Mock()
        windows = list(window_owners(texts))
        vector.search.return_value = [(windows[1], .99), (windows[2], .98), ("library", .8)]
        hits = HybridCampusRetriever(vector).search(texts, "library")
        self.assertEqual([body for body, _ in hits], texts[:2])
        self.assertLessEqual(max(map(len, vector.search.call_args.args[0])), 300)

    def test_vector_error_falls_back_for_rest_of_request(self):
        vector = Mock()
        vector.search.side_effect = RuntimeError()
        hybrid = HybridCampusRetriever(vector)
        args = (["gym", "dining"], "gym", 3)
        for _ in range(2):
            self.assertEqual(hybrid.search(*args), rank_entries(*args))
        self.assertTrue(hybrid.degraded)
        vector.search.assert_called_once()
