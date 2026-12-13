"""Offline replay. No outbound model or search requests."""
from datetime import date
from dataclasses import replace
import json
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch, Mock

from streamlit.testing.v1 import AppTest
from campus_policy import budget_for, needs_review, evidence_policy, priority
from campus_precision import guide_answer
from campus_sources import assemble, Check
from documents import SourceChunk, read_document, text_document
from model_services import load_services, ModelSession, campus_reviewer
from rag_core import answer_document
from test_model_services import response

SETTINGS = {"TENCENT_API_KEY": "mock", "TENCENT_API_BASE_URL": "https://tokenhub.tencentmaas.com/v1",
            "MODEL_SERVICES_JSON": "", "MODEL_SERVICES_CONFIG": "", "TAVILY_API_KEY": "mock"}


def plan(q):
    return json.dumps({"action": "web_search", "query": q})


def link(path, text):
    url = "https://example.org/" + path
    return SourceChunk(text, "web", locations=(url,), url=url)


class AdaptiveTests(TestCase):
    @classmethod
    def setUpClass(cls):
        html, cls.checks = assemble()
        cls.doc = read_document(html, "xili.html")

    def test_scoped_conflicts_and_staleness(self):
        for q, expected in [("3栋健身房几点开门", True), ("7B健身房几点开门", False),
                            ("西丽哪里能健身", False), ("洗衣烘干收费吗", False)]:
            note = guide_answer(self.doc, q)
            self.assertIs(needs_review(note, self.checks, q, date(2026, 12, 14)), expected)
            self.assertTrue(needs_review(note, self.checks, q, date(2028, 1, 1)))
        by_id = {c.entry: c for c in self.checks if c.conflict}
        self.assertEqual(priority(by_id["XC-SHUTTLE-003"]), ("guide", "10:20"))
        gym = guide_answer(self.doc, "3栋健身房几点开门")
        notes = evidence_policy(gym.sources, self.checks, "3栋健身房几点开门")
        self.assertIn("10:00–12:00", notes)
        self.assertNotIn("6D", notes)

    def test_equal_rank_conflict_and_historical_only(self):
        c = Check("A", "fee", "费用", ({"kind":"official", "value":"1"}, {"kind":"official", "value":"2"}))
        self.assertEqual(priority(c), ("unresolved", None))
        self.assertEqual(priority(replace(c, rows=({"kind":"previous", "value":"3"},))), ("historical", None))
        self.assertEqual(priority(replace(c, rows=c.rows + ({"kind":"official_notice","value":"4"},))), ("official","4"))

    def test_budget_without_api(self):
        self.assertEqual(budget_for("怎么预约？").web, 1)
        self.assertEqual(budget_for("Where and when can I study?").web, 2)
        self.assertEqual(budget_for("Any gyms nearby?").web, 3)
        self.assertEqual(budget_for("宿舍电器的功率限制是多少？").web, 1)

    def test_three_web_hops_with_duplicate_tracking_links(self):
        search = Mock(side_effect=[[link("a?utm_source=abc","第一家场馆")],
                                   [link("a#contact","重复网页"), link("b","第二家场馆")],
                                   [link("c","第二家场馆"), link("d","第三家场馆")]])
        calls = Mock(side_effect=[plan(f"大学城场馆 {k}") for k in ("位置","设施","价格","电话")])
        r = answer_document(text_document("场馆信息"), "附近场馆价格", agentic=True,
                            model_call=calls, campus_checks=(), web_search=search, source_limit=6)
        self.assertEqual(search.call_count, 3)
        self.assertEqual(r.reason_code, "budget_exhausted")
        self.assertEqual([s.new_hits for s in r.retrieval_steps[1:]], [1, 1, 1])
        self.assertIn('"web_searches_remaining": 0', calls.call_args.args[0])
        self.assertEqual(len([s for s in r.candidates if s.url]), 3)

    def test_second_hop_private_query_blocked(self):
        search = Mock(return_value=[])
        calls = Mock(side_effect=[plan("附近场馆"),plan("学号 12345678")])
        r = answer_document(text_document("场馆"), "附近场馆", agentic=True,
                            model_call=calls, campus_checks=(), web_search=search)
        search.assert_called_once()
        self.assertEqual(r.reason_code, "private_query")

    def test_bounded_repair_and_recheck(self):
        quote = "校园阅读室每周六开放。"
        draft = json.dumps({"answerable":True, "claims":[{"text":quote,"source_id":1,"quote":quote}]})
        flag = json.dumps({"complete":False,"issues":[{"source_id":1,"quote":quote,"reason":"复核"}]})
        for q, limit in [("阅读室开放吗",1), ("附近阅读室开放吗",2)]:
            calls = Mock(side_effect=[draft,flag]*(limit+1))
            result = answer_document(text_document(quote), q, model_call=calls, strict_grounding=True,
                                     review_conditions=True, campus_checks=())
            self.assertEqual(result.status,"unverified")
            self.assertEqual(calls.call_count, 2*(limit+1))

    @patch.dict(os.environ, SETTINGS)
    def test_reviewer_cannot_generate_or_receive_other_documents(self):
        ds = load_services(campus=True)[0]
        hy = campus_reviewer(ds)
        self.assertIsNone(campus_reviewer(replace(ds,base_url="https://custom.invalid")))
        s = ModelSession()
        s.approve(ds, "doc", hy)
        with patch("requests.post") as send:
            for phase, doc in [("rewrite","doc"),("answer","doc"),("review","other")]:
                with self.assertRaises(RuntimeError):
                    s.call(hy,doc,"private",phase)
            s.revoke()
            with self.assertRaises(RuntimeError):
                s.call(hy,"doc","private","review")
            send.assert_not_called()

    @patch.dict(os.environ, SETTINGS)
    def test_preview_and_two_real_model_routes_with_mock_transport(self):
        quote = "港中大（深圳）大学图书馆位于龙岗区龙翔大道2001号。"
        draft = json.dumps({"action":"answer","answerable":True,
                            "claims":[{"source_id":1,"quote":quote,"text":"大学图书馆在龙岗。"}]})
        passed = '{"complete":true,"issues":[],"verified":[{"claim_id":1,"source_id":1}]}'
        with patch("requests.Session.post", side_effect=[response(draft),response(passed)]) as send:
            app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py")),default_timeout=10).run()
            next(c for c in app.checkbox if c.label=="每次发送前查看内容").check().run()
            app.chat_input[0].set_value("龙岗图书馆在哪里？").run()
            for i, model in enumerate(["deepseek-v4.1-flash","hy4-flash"]):
                self.assertFalse(app.exception)
                self.assertTrue(any("模型："+model in t.value for t in app.text))
                self.assertEqual(send.call_count,i)
                next(b for b in app.button if b.label=="确认发送本次内容").click().run()
            self.assertFalse(app.exception)
            self.assertEqual([c.kwargs["json"]["model"] for c in send.call_args_list],
                             ["deepseek-v4.1-flash","hy4-flash"])
            self.assertEqual(app.session_state.conversation.turns[-1].result.review_status,"passed")
