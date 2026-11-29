import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from campus_guide import SKILL_PATH, load_campus_skill
from test_model_services import response


class CampusSkillTests(unittest.TestCase):
    def test_missing_section_is_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "SKILL.md"
            path.write_text("## Evidence assessment\n检索规则\n", encoding="utf-8")
            with patch("campus_guide.SKILL_PATH", path):
                with self.assertRaisesRegex(ValueError, "缺少"):
                    load_campus_skill()

    def test_campus_app_uses_loaded_skill_in_both_model_phases(self):
        evidence, answer = load_campus_skill()
        self.assertIn("优先找西丽", evidence)
        self.assertIn("明确区分西丽园区", answer)

        with TemporaryDirectory() as directory:
            edited_skill = Path(directory) / "SKILL.md"
            edited_skill.write_text(
                SKILL_PATH.read_text(encoding="utf-8").replace(
                    "## Evidence assessment\n", "## Evidence assessment\n临时检索规则。\n"
                ) + "\n临时回答规则。\n",
                encoding="utf-8",
            )
            with patch("campus_guide.SKILL_PATH", edited_skill), patch.dict(os.environ, {
                "TENCENT_API_KEY": "test",
                "TENCENT_API_BASE_URL": "https://example.invalid/v1",
                "MODEL_SERVICES_CONFIG": "",
                "MODEL_SERVICES_JSON": "",
            }), patch("model_services.requests.post", side_effect=[
                response('{"action":"answer"}'),
                response('{"answerable":false,"reason_code":"insufficient_evidence"}'),
            ]) as post:
                app = AppTest.from_file(str(Path(__file__).with_name("xili_app.py"))).run()
                self.assertFalse(app.exception)
                next(b for b in app.button if b.label == "确认接收方并允许当前文档问答").click().run()
                app.chat_input[0].set_value("龙岗图书馆在哪里？").run()
                self.assertFalse(app.exception)
                self.assertEqual([r["phase"] for r in app.session_state.model_session.records],
                                 ["assess_evidence", "answer"])
                prompts = [call.kwargs["json"]["messages"][0]["content"] for call in post.call_args_list]
                self.assertIn("临时检索规则。", prompts[0])
                self.assertIn("临时回答规则。", prompts[1])
                self.assertNotIn("临时回答规则。", prompts[0])
                self.assertNotIn("临时检索规则。", prompts[1])
