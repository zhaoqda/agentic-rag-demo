import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from test_model_services import response


class CampusLanguageTests(unittest.TestCase):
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
                             ["translate_query", "assess_evidence", "answer"])
            next(b for b in app.button if b.label == "中文").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(b.label == "EN" for b in app.button))
            self.assertEqual(len(app.session_state.conversation.turns), 1)
