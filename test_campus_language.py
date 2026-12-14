import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from test_model_services import response


class CampusLanguageTests(unittest.TestCase):
    def test_building_labels_follow_the_cited_number(self):
        from documents import SourceChunk
        from grounding import validate_answer

        quote = "自习室位于 6 栋一楼。"
        source = SourceChunk(quote, "guide.html")
        for label in ("六栋", "6 栋", "Building 6号栋", "十六栋", "7 栋"):
            with self.subTest(label=label):
                raw = json.dumps({"answerable": True, "claims": [
                    {"text": f"Study room in {label}.", "source_id": 1, "quote": quote}
                ]})
                result = validate_answer(raw, [source], "Where can I study?", citation_language="en")
                if label in ("十六栋", "7 栋"):
                    self.assertEqual(result.reason_code, "answer_language")
                else:
                    self.assertEqual(result.answer, "Study room in Building 6. [Source 1]")
                    self.assertEqual(result.sources[0].text, quote)

    def test_english_claims_retry_once_and_keep_original_quotes(self):
        from campus_knowledge import GUIDE_PATH
        from documents import read_document
        from rag_core import answer_document

        doc = read_document(GUIDE_PATH.read_bytes(), GUIDE_PATH.name)
        quote = "港中大（深圳）大学图书馆位于龙岗区龙翔大道2001号。"

        def draft(text):
            return json.dumps({"action": "answer", "answerable": True, "claims": [
                {"text": text, "source_id": 1, "quote": quote}
            ]})

        for fast in (True, False):
            for final_text, status in [("The library is in Longgang.", "answered"),
                                       ("图书馆位于龙岗。", "unverified")]:
                with self.subTest(fast=fast, status=status):
                    calls = []
                    replies = iter([draft("Location: 龙岗"), draft(final_text)])

                    def model(prompt, phase, chunks):
                        calls.append(phase)
                        return next(replies)

                    result = answer_document(doc, "龙岗图书馆在哪里？", model_call=model,
                                             answer_language="en", fast_answer=fast, agentic=fast)
                    self.assertEqual(calls, ["assess_evidence" if fast else "answer", "answer"])
                    self.assertEqual(result.status, status)
                    self.assertNotIn("龙岗", result.answer)
                    if status == "answered":
                        self.assertIn(quote, result.sources[0].text)
                    else:
                        self.assertEqual(result.reason_code, "answer_language")

    def test_switch_language_searches_chinese_sources_and_preserves_history(self):
        quote = "港中大（深圳）大学图书馆位于龙岗区龙翔大道2001号。"
        answer = json.dumps({"answerable": True, "claims": [
            {"text": "The CUHK-Shenzhen library is at 2001 Longxiang Avenue, Longgang.", "source_id": 1, "quote": quote}
        ]}, ensure_ascii=False)
        with patch.dict(os.environ, {
            "TENCENT_API_KEY": "test", "TENCENT_API_BASE_URL": "https://example.invalid/v1",
            "MODEL_SERVICES_CONFIG": "", "MODEL_SERVICES_JSON": "", "TAVILY_API_KEY": "test",
        }), patch("model_services.requests.post", side_effect=[
            response('{"query":"龙岗图书馆在哪里？"}'),
            response('{"action":"answer"}'),
            response(answer),
            response('{"complete":true,"issues":[],"verified":[{"claim_id":1,"source_id":1}]}'),
        ]) as post:
            app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py"))).run()
            next(b for b in app.button if b.label == "EN").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(b.label == "中文" for b in app.button))
            self.assertIn("Ask about campus life", app.chat_input[0].placeholder)
            self.assertFalse(app.chat_input[0].disabled)
            post.assert_not_called()
            app.chat_input[0].set_value("Where is the Longgang library?").run()
            self.assertFalse(app.exception)
            turn = app.session_state.conversation.turns[0]
            self.assertEqual(turn.result.status, "answered")
            self.assertEqual(turn.result.retrieval_steps[0].query, "龙岗图书馆在哪里？")
            self.assertIn("[Source 1]", turn.result.answer)
            self.assertIn(quote, turn.result.sources[0].text)
            self.assertEqual([r["phase"] for r in app.session_state.model_session.records],
                             ["translate_query", "assess_evidence", "answer", "review"])
            app.selectbox(key="rating_1").set_value("wrong").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state.campus_ratings, {1: "wrong"})
            self.assertEqual(post.call_count, 4)
            next(b for b in app.button if b.label == "中文").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(b.label == "EN" for b in app.button))
            self.assertEqual(len(app.session_state.conversation.turns), 1)
            self.assertEqual(app.selectbox(key="rating_1").value, "wrong")
            app.checkbox(key="clear_confirm").check().run()
            next(b for b in app.button if b.label == "清空对话").click().run()
            self.assertFalse(app.exception)
            self.assertNotIn("campus_ratings", app.session_state)
            self.assertEqual(post.call_count, 4)

    def test_mode_switch_routes_future_questions_and_keeps_history(self):
        settings = {
            "TENCENT_API_BASE_URL": "https://tokenhub.tencentmaas.com/v1",
            "TENCENT_API_KEY": "test", "TENCENT_MODEL": "hy4-flash",
            "MODEL_SERVICES_CONFIG": "", "MODEL_SERVICES_JSON": "",
        }
        with patch.dict(os.environ, settings), patch("model_services.requests.Session.post", return_value=response()) as post:
            app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py"))).run()
            menu = app.radio(key="campus_answer_service")
            self.assertEqual(menu.value, "deepseek-v4.1-flash")
            self.assertEqual(menu.options, ["日常版 · DeepSeek Flash", "深思版 · Kimi Pro Highspeed"])
            for i, model in enumerate(("deepseek-v4.1-flash", "kimi-k3.1-pro-highspeed")):
                post.reset_mock()
                app.radio(key="campus_answer_service").set_value(model).run()
                post.assert_not_called()
                self.assertTrue(any(model in c.value for c in app.caption))
                app.chat_input[0].set_value("哪里能健身？").run()
                self.assertFalse(app.exception)
                self.assertTrue(post.called)
                for request in post.call_args_list:
                    body = request.kwargs["json"]
                    self.assertEqual(body["model"], model)
                    if model.startswith("kimi"):
                        self.assertNotIn("temperature", body)
                        self.assertEqual(body["reasoning_effort"], "low")
                        self.assertEqual(body["max_completion_tokens"], 4096)
                        self.assertNotIn("max_tokens", body)
                    else:
                        self.assertEqual(body["thinking"], {"type": "disabled"})
                turns = app.session_state.conversation.turns
                self.assertEqual(len(turns), i + 1)
                self.assertEqual(turns[-1].model, model)
            app.button(key="campus_language_button").click().run()
            self.assertEqual(app.radio(key="campus_answer_service").value, "kimi-k3.1-pro-highspeed")
