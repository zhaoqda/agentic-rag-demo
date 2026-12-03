import json
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import requests
from streamlit.testing.v1 import AppTest

from documents import SourceChunk, text_document
from rag_core import answer_document
from test_model_services import response
from web_search import search_web


QUERY = "西丽附近哪里能打印？"
TERM = "深圳南山长岭陂打印店"
WEB = SourceChunk("示例打印店提供打印服务。", "联网搜索 · 测试来源",
                  locations=("https://example.org/print",), url="https://example.org/print")
DOC = text_document("西丽校园指南。打印店信息待核实。")
PLAN = json.dumps({"action": "web_search", "query": TERM}, ensure_ascii=False)
ANSWER = json.dumps({"answerable": True, "claims": [
    {"text": WEB.text, "source_id": 2, "quote": WEB.text},
]}, ensure_ascii=False)


class WebSearchTests(unittest.TestCase):
    def test_agent_routes_to_web_and_retains_source(self):
        search = Mock(return_value=[WEB])
        caller = Mock(side_effect=[PLAN, '{"action":"answer"}', ANSWER])
        result = answer_document(DOC, QUERY, agentic=True, model_call=caller, web_search=search)
        search.assert_called_once_with(TERM)
        self.assertEqual(result.status, "answered")
        self.assertEqual(result.sources, (WEB,))
        self.assertEqual([step.channel for step in result.retrieval_steps], ["local", "web"])
        self.assertIn(WEB.url, caller.call_args.args[0])

    def test_local_evidence_can_avoid_web_and_web_budget_is_one(self):
        search = Mock(return_value=[WEB])
        result = answer_document(DOC, QUERY, agentic=True,
                                 model_call=Mock(side_effect=['{"action":"answer"}', '{"answerable":false}']),
                                 web_search=search)
        search.assert_not_called()
        self.assertEqual(len(result.retrieval_steps), 1)
        result = answer_document(DOC, QUERY, agentic=True, model_call=Mock(return_value=PLAN),
                                 web_search=search)
        search.assert_called_once()
        self.assertEqual(result.reason_code, "budget_exhausted")

    def test_provider_failure_keeps_local_evidence(self):
        search = Mock(side_effect=RuntimeError("timeout"))
        result = answer_document(DOC, QUERY, agentic=True, model_call=Mock(return_value=PLAN),
                                 web_search=search)
        self.assertEqual(result.status, "insufficient")
        self.assertEqual(result.reason_code, "web_unavailable")
        self.assertTrue(result.candidates)

    def test_provider_response_filters_invalid_and_duplicate_links(self):
        post_response = Mock()
        post_response.json.return_value = {"results": [
            {"title": "测试", "url": WEB.url, "content": WEB.text},
            {"title": "重复", "url": WEB.url, "content": WEB.text},
            {"title": "无效", "url": "file:///tmp/test", "content": "无效"},
        ]}
        with patch.dict(os.environ, {"TAVILY_API_KEY": "test"}), patch(
            "web_search.requests.post", return_value=post_response
        ) as post:
            results = search_web(TERM)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].url, WEB.url)
            self.assertFalse(post.call_args.kwargs["json"]["include_answer"])
            self.assertEqual(post.call_args.kwargs["json"]["query"], TERM)
            post.side_effect = requests.Timeout()
            with self.assertRaisesRegex(RuntimeError, "暂时不可用"):
                search_web(TERM)

    def test_app_previews_web_query_and_replays_only_once(self):
        with patch.dict(os.environ, {
            "TENCENT_API_KEY": "test",
            "TENCENT_API_BASE_URL": "https://example.invalid/v1",
            "MODEL_SERVICES_CONFIG": "",
            "MODEL_SERVICES_JSON": "",
            "TAVILY_API_KEY": "test",
        }), patch("web_search.search_web", return_value=[WEB]) as search, patch(
            "model_services.requests.post", side_effect=[
                response(PLAN),
                response('{"action":"answer"}'),
                response('{"answerable":false,"reason_code":"insufficient_evidence"}'),
            ]
        ):
            app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py"))).run()
            self.assertTrue(next(c for c in app.checkbox if c.label == "允许 Agent 联网补检").value)
            next(c for c in app.checkbox if c.label == "每次发送前查看内容").check().run()
            next(b for b in app.button if b.label == "确认接收方并允许当前文档问答").click().run()
            app.chat_input[0].set_value(QUERY).run()
            self.assertFalse(app.exception)
            for phase in ("assess_evidence", "web_search", "assess_evidence", "answer"):
                self.assertEqual(app.session_state.preview_flow.pending["phase"], phase)
                if phase == "web_search":
                    search.assert_not_called()
                next(b for b in app.button if b.label == "确认发送本次内容").click().run()
                self.assertFalse(app.exception)
            search.assert_called_once_with(TERM)
            self.assertEqual(len(app.session_state.conversation.turns), 1)
