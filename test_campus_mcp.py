import json
from pathlib import Path
import subprocess
import sys
import unittest

from campus_knowledge import GUIDE_PATH, load_entries, parse_guide
from documents import read_document


class CampusMcpTests(unittest.TestCase):
    def test_guide_and_retriever_share_html_entries(self):
        entries = load_entries()
        doc = read_document(GUIDE_PATH.read_bytes(), "西丽生活指南.html")
        self.assertEqual([p.text for p in doc.passages], [e.text for e in entries])
        self.assertEqual([p.locations for p in doc.passages], [(e.entry_id,) for e in entries])
        self.assertTrue(any("https://library.cuhk.edu.cn" in e.text for e in entries))

    def test_image_descriptions_are_searchable_and_scripts_ignored(self):
        fixture = '<article data-entry-id="XL-99"><h2>示例图</h2><figure><img src="data:image/png;base64,AA" alt="示例门口"><figcaption>示例位置图</figcaption></figure><script>ignore_me()</script></article>'
        entry = parse_guide(fixture)[0]
        self.assertIn("图片说明：示例门口", entry.text)
        self.assertIn("示例位置图", entry.text)
        self.assertNotIn("ignore_me", entry.text)
        self.assertNotIn("base64", entry.text)

    def test_duplicate_entry_id_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_guide('<article data-entry-id="XL-01">A</article><article data-entry-id="XL-01">B</article>')

    def test_stdio_protocol_and_read_only_tools(self):
        def request(id, method, params=None):
            value = {"jsonrpc": "2.0", "method": method}
            if id is not None:
                value["id"] = id
            if params is not None:
                value["params"] = params
            return value

        messages = [
            request(1, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                      "clientInfo": {"name": "test", "version": "1"}}),
            request(None, "notifications/initialized"),
            request(2, "tools/list"),
            request(3, "tools/call", {"name": "search_campus", "arguments": {"query": "大学图书馆 龙岗", "limit": 3}}),
            request(4, "tools/call", {"name": "get_campus_entry", "arguments": {"entry_id": "LG-01"}}),
            request(5, "tools/call", {"name": "search_campus", "arguments": {"query": "unrelatedquartzxyz"}}),
            request(6, "tools/call", {"name": "search_campus", "arguments": {"query": "图书馆", "limit": 100}}),
        ]
        before = GUIDE_PATH.read_bytes()
        run = subprocess.run([sys.executable, str(Path(__file__).with_name("campus_mcp.py"))],
                             input="\n".join(json.dumps(m) for m in messages) + "\n",
                             capture_output=True, text=True, check=True, timeout=10)
        self.assertEqual(run.stderr, "")
        replies = {r["id"]: r["result"] for r in map(json.loads, run.stdout.splitlines())}
        self.assertEqual(set(replies), {1, 2, 3, 4, 5, 6})
        self.assertEqual(replies[1]["protocolVersion"], "2025-11-25")
        self.assertEqual({tool["name"] for tool in replies[2]["tools"]},
                         {"search_campus", "get_campus_entry"})
        self.assertTrue(all(tool["annotations"]["readOnlyHint"] for tool in replies[2]["tools"]))

        def content(id):
            return json.loads(replies[id]["content"][0]["text"])

        self.assertEqual(content(3)["entries"][0]["entry_id"], "LG-01")
        self.assertEqual(content(4)["entry_id"], "LG-01")
        self.assertIn("https://library.cuhk.edu.cn", content(4)["text"])
        self.assertEqual(content(5)["status"], "no_match")
        self.assertTrue(replies[6]["isError"])
        self.assertEqual(GUIDE_PATH.read_bytes(), before)
