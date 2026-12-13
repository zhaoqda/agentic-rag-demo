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

    def test_rerank_ties_by_scope_source_and_date_without_dropping_conflicts(self):
        from datetime import date
        from campus_ranking import rerank
        old = "XC-A 地点\nsource：住户\nverified_at：2022-01-01"
        recent = old.replace("2022", "2026")
        official = recent.replace("住户", "官方")
        remote = official.replace("XC-", "LG-")
        rows = [(s, 1) for s in (remote, old, recent, official)]
        result = rerank(rows, "西丽地点", date(2026, 2, 1))
        self.assertEqual([s for s, _ in result], [official, recent, old, remote])
        self.assertEqual(rerank(rows, "龙岗地点")[0][0], remote)

    def test_compound_retrieval_covers_distinct_topics(self):
        from campus_sources import assemble
        from documents import read_document
        from rag_core import retrieve_document
        document = read_document(assemble()[0], "campus.html")
        hits = retrieve_document(document, "西丽哪里能健身打球和自习", source_limit=6)
        self.assertTrue({h.locations[0] for h in hits} >=
                         {"XC-SPORT-001", "XC-SPORT-002", "XC-STUDY-001"})

    def test_facets_keep_routes_and_buildings_together(self):
        from campus_ranking import facets
        self.assertEqual(facets("西丽和龙岗之间的校车怎么坐"), [])
        self.assertEqual(facets("3栋和7B健身房"), [])
        self.assertEqual(facets("gym, laundry and library"), ["gym", "laundry", "library"])

    def test_hybrid_with_real_chroma_and_controlled_embeddings(self):
        from vector_retrieval import VectorRetriever
        index = VectorRetriever(lambda texts: [[1., 0.] if t in ("exercise", "gym") else [0., 1.]
                                               for t in texts])
        self.addCleanup(index.clear)
        hybrid = HybridCampusRetriever(index)
        self.assertEqual(hybrid.search(["canteen", "gym"], "exercise", 1)[0][0], "gym")
        self.assertFalse(hybrid.degraded)
