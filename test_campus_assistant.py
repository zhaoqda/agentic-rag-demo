"""Offline tests of the assistant actions, document checks and privacy boundaries."""

from datetime import datetime, time, timedelta
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from campus_live import snapshot, outdoor_tip, maps, weather
from campus_personal import clean, extract, contextual, clarify, contextual_followup
from campus_plan import SZ, plan, parse_trip, calendar_file, metro_backup, timetable
from campus_quick import focused_text, shuttle_key
from campus_quality import gate, normalized_question, validate_counts, priority, topic
from campus_notices import mask, notice_item, compare_notice, scan
from campus_sources import assemble, review_id
from documents import read_document

NOW = datetime(2026, 12, 13, 1, 30, tzinfo=SZ)
DAY = NOW.date() + timedelta(days=1)


def zh(a, b):
    return a


class CampusAssistant(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read_document(assemble()[0], "guide.html")
        cls.entries = {p.locations[0]: p.text for p in cls.doc.passages}

    def test_preferences(self):
        self.assertEqual(extract("我住7C，预算有限"), {"home": "west", "meal": "value"})
        self.assertEqual(extract("室友住在7B，我不爱跑步"), {})
        self.assertEqual(clean({"room": "705", "home": "west", "meal": ["bad"]}), {"home": "west"})
        self.assertEqual(contextual("3栋外卖在哪", {"home": "west"}), "3栋外卖在哪")
        self.assertIn("西区", contextual("外卖在哪", {"home": "west"}))

    def test_prompt(self):
        self.assertEqual(
            parse_trip("明早九点去龙岗上课，先吃早餐", NOW),
            dict(day=DAY, target=time(9), breakfast=True, reverse=False),
        )
        self.assertEqual(parse_trip("去龙岗二十二点之前到", NOW)["target"], time(22))
        self.assertEqual(parse_trip("周天去龙岗十一点半前到", NOW)["day"], NOW.date())
        self.assertTrue(parse_trip("Plan a shuttle from Longgang tomorrow by 9 pm", NOW)["reverse"])
        self.assertIsNone(parse_trip("龙岗图书馆在哪", NOW))

    def test_plan(self):
        result = plan(self.entries, NOW, DAY, time(9), breakfast=True)
        self.assertEqual(
            [d.strftime("%H:%M") for _, d in result.events],
            ["06:40", "07:00", "07:15", "07:30", "08:25", "09:00"],
        )
        self.assertIn("DTSTART:20261213T224000Z", calendar_file(result, False, NOW))
        self.assertTrue(plan(self.entries, NOW, DAY, time(9), walk=30, breakfast=True).breakfast_skipped)
        self.assertEqual(plan(self.entries, NOW, DAY, time(7)).reason, "late")
        self.assertEqual(plan(self.entries, NOW, NOW.date(), time(1)).reason, "past")
        self.assertEqual(metro_backup(self.entries, DAY, time(9), 15)[0].time(), time(7, 51))
        self.assertEqual(
            plan({**self.entries, "XC-SHUTTLE-002": "REV-01"}, NOW, DAY, time(9)).reason, "verify"
        )

    def test_direction(self):
        self.assertEqual(shuttle_key("下一班校车几点 · 龙岗 → 西丽", NOW), "XC-SHUTTLE-003")
        self.assertEqual(
            shuttle_key("下一班校车几点 · 龙岗 → 西丽", NOW + timedelta(days=1)), "XC-SHUTTLE-001"
        )
        self.assertEqual(timetable(self.entries, True, False)[1][0][1], None)
        self.assertEqual(timetable(self.entries, True, True)[1][0][0], "21:00")

    def test_clarify(self):
        self.assertIn("7B 栋", clarify("健身房几点关门", {}, False)[1])
        self.assertIsNone(clarify("7B健身房几点关门", {}, False))
        self.assertIsNone(clarify("外卖在哪取", {"home": "west"}, False))
        self.assertIn("7B", contextual_followup("那周末呢", "健身房 7B 栋"))
        key = "XC-SPORT-001"
        self.assertIn("住户记录", focused_text("健身房几点开门 · 5 栋", key, self.entries[key], zh))
        self.assertFalse(focused_text("健身房几点开放 · 7B 栋", key, self.entries[key] + "REV-", zh))

    def test_notice(self):
        body = mask("2026-12-16 西丽校车 18:30，学号 12345678，a@example.org 7B-1234")
        self.assertNotIn("1234", body)
        self.assertNotIn("@", body)
        changes = compare_notice(body, self.entries["XC-SHUTTLE-002"])
        self.assertEqual(changes["dates"], ["2026-12-16"])
        self.assertEqual(changes["new"], ["18:30"])
        with self.assertRaises(ValueError):
            scan(b"", False)
        with self.assertRaises(ValueError):
            notice_item("", "测试", "学号 12345678", DAY)

    def test_gate(self):
        code, item = notice_item("XC-SHUTTLE-002", "校车通知", "西丽校车工作日班次请先查询预约页面。", DAY)
        candidate, lost = gate(self.doc, [], item)
        self.assertFalse(lost)
        self.assertTrue(any(review_id(code) in p.text for p in candidate.passages))
        self.assertFalse(any(review_id(code) in p.text for p in self.doc.passages))
        with patch("campus_quality._coverage", side_effect=lambda doc: set() if doc is self.doc else {("Q","A")}):
            self.assertEqual(gate(self.doc, [], item)[1], {("Q", "A")})

    def test_report(self):
        self.assertEqual(normalized_question("请问，班车如何预约？"), normalized_question("校车怎么预约"))
        self.assertNotEqual(normalized_question("从西丽到龙岗"), normalized_question("从龙岗到西丽"))
        for obj in [{"bus": False}, {"private": 2}, {"food": 0}]:
            with self.assertRaises(ValueError):
                validate_counts(obj)
        self.assertGreater(priority(topic("校车"), 2), priority("printing", 3))

    def test_weather(self):
        data = {
            "current": {"time": "2026-12-13T01:30", "temperature_2m": 20, "precipitation": 1},
            "hourly": {"time": ["2026-12-14T07:00"], "precipitation_probability": [60]},
        }
        with patch("campus_live._read", return_value=data) as call:
            result = snapshot(NOW, False)
            self.assertEqual(call.call_count, 1)
            self.assertIn("60%", outdoor_tip(result, NOW, datetime.combine(DAY, time(7, 15), SZ), zh))
            self.assertFalse(outdoor_tip(result, NOW + timedelta(minutes=16), None, zh))
            with self.assertRaises(ValueError):
                weather(NOW + timedelta(hours=2))
        self.assertTrue(maps("长岭陂").startswith("https://uri.amap.com/"))
        with patch("campus_live._read", side_effect=ValueError):
            self.assertIsNone(snapshot(NOW, False)["weather"])

    def test_tools_offline(self):
        with patch("requests.get") as get, patch("requests.post") as post:
            for tool in ["mem", "trip", "near", "scan"]:
                with self.subTest(tool=tool):
                    app = AppTest.from_file(
                        str(Path(__file__).with_name("xili_app.py")), default_timeout=10
                    ).run()
                    app.button(key="open_" + tool).click().run()
                    self.assertFalse(app.exception)
            get.assert_not_called()
            post.assert_not_called()
