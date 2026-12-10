import http.client
import json
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from app import host
from app.server import make_server

KEY = "sk-test0123456789abcdef"


def turn(say, act="guess", secret="折射", card=None):
    return json.dumps({"say": say, "act": act, "secret": secret, "notes": "私记", "card": card},
                      ensure_ascii=False)


class Recorder:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, key, model, messages, deadline):
        self.calls.append({"key": key, "model": model, "messages": messages})
        return self.replies.pop(0)


class PromptTests(unittest.TestCase):
    def test_prompt_carries_the_skill_and_protocol(self):
        prompt = host.system_prompt({"category": "general", "scope": "全部", "teacher": "guide"})
        self.assertIn("由核向外", prompt)
        self.assertIn("居民复述", prompt)
        self.assertIn("命名六刀", prompt)
        self.assertIn("随身口令", prompt)
        self.assertIn("网页版说话方式", prompt)
        self.assertLess(prompt.index("运行手册"), prompt.index("网页版说话方式"))

    def test_named_quick_game_adds_its_section(self):
        prompt = host.system_prompt({"category": "general", "scope": "全部", "teacher": "guide",
                                     "mode_title": "近邻分茎", "mode_group": "快局"})
        self.assertIn("代入测试", prompt)

    def test_parse_and_leak_check(self):
        parsed = host.parse_turn("```json\n" + turn("第一条线索。") + "\n```")
        self.assertEqual(parsed["act"], "guess")
        self.assertTrue(host.leaks("它就是折 射呀", "折射"))
        self.assertFalse(host.leaks("一束光拐了个弯", "折射"))


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.server = make_server(port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def post(self, path, body, key=KEY):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        headers = {"Content-Type": "application/json"}
        if key is not None:
            headers["X-DeepSeek-Key"] = key
        conn.request("POST", path, json.dumps(body).encode(), headers)
        response = conn.getresponse()
        data = json.loads(response.read())
        conn.close()
        return response.status, data

    def test_round_flow_keeps_secret_and_key_private(self):
        fake = Recorder(turn("有一种东西，走着走着就换了方向。"),
                        turn("它就是折射。"),  # leaks, must be regenerated
                        turn("对，揭晓！现在我宣布抹除……", act="explain", secret=""))
        with patch.object(host, "_call", fake):
            status, session = self.post("/api/host/sessions", {"category": "physics", "teacher": "maker"})
            self.assertEqual(status, 201)
            self.assertEqual(session["act"], "guess")
            status, session = self.post(f"/api/host/sessions/{session['id']}/turn",
                                        {"text": "光？", "revision": session["revision"]})
        self.assertEqual(status, 200)
        self.assertEqual(session["act"], "explain")
        dumped = json.dumps(session, ensure_ascii=False)
        self.assertNotIn("私记", dumped)
        self.assertNotIn(KEY, dumped)
        self.assertEqual([m["role"] for m in session["transcript"]], ["host", "player", "host"])
        self.assertTrue(all(c["key"] == KEY for c in fake.calls))
        self.assertEqual(fake.calls[0]["messages"][0]["role"], "system")
        stored = self.server.hosts.sessions[session["id"]]
        self.assertNotIn(KEY, json.dumps(stored.messages, ensure_ascii=False))
        self.assertNotIn(KEY, json.dumps(stored.setup, ensure_ascii=False))

    def test_card_is_returned(self):
        card = {"term": "折射", "name": "斜入弯光", "explanation": "……", "transfer": "想想水里的筷子"}
        fake = Recorder(turn("第一条线索。"), turn("本质卡片如下……", act="done", secret="", card=card))
        with patch.object(host, "_call", fake):
            _, session = self.post("/api/host/sessions", {"category": "physics"})
            _, session = self.post(f"/api/host/sessions/{session['id']}/turn", {"text": "收"})
        self.assertEqual(session["card"]["name"], "斜入弯光")
        self.assertEqual(session["act"], "done")

    def test_missing_or_bad_key(self):
        status, body = self.post("/api/host/sessions", {"category": "general"}, key=None)
        self.assertEqual(status, 401)
        status, body = self.post("/api/host/sessions", {"category": "general"}, key="bad key!")
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()


class CacheTests(unittest.TestCase):
    def test_code_urls_are_versioned(self):
        server = make_server(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
            conn.request("GET", "/")
            response = conn.getresponse()
            page = response.read().decode()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertIn(f'src="main.js?v={server.code_version}"', page)
            conn.request("GET", "/main.js")
            script = conn.getresponse().read().decode()
            self.assertIn(f"from './host.js?v={server.code_version}'", script)
            conn.close()
        finally:
            server.shutdown()
            server.server_close()
