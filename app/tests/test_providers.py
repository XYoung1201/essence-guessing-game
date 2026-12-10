import io
import json
import os
import unittest
import urllib.error
import urllib.request
from email.message import Message
from unittest.mock import patch

from app import providers


TURN = {"reply": "把折线挪到一边，两层纸的边还会重合吗？", "verdict": "retry"}
CONTEXT = {
    "stage": "explain",
    "teacher": "guide",
    "concept": {
        "term": "轴对称",
        "aliases": ["镜面对称"],
        "scope": "平面图形",
        "clue": "有一种变动会保住它的样子。",
        "definition": "沿某条直线折叠后两部分完全重合。",
        "example": "正方形沿一条对角线折叠。",
        "boundary": "两部分面积一样也可能对不齐。",
        "scene": "居民手里有一张纸。",
        "model": "用折线两侧能否完全重合来判。",
        "objects": ["一张纸", "一条折线"],
    },
    "history": [{"role": "user", "text": "我先比较了纸的面积。"}],
    "learner_work": {"mechanism": "我先看线两侧的部分怎样配在一起。"},
    "answer": "我觉得两侧面积相同就够了。",
    "objective": "检查重合这个条件。",
    "reference_reply": "两块面积一样的纸一定能对齐吗？",
}


def chat_response(content):
    return {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": content}}]}


class Response(io.BytesIO):
    """Wire response at urllib's HTTPS handler, before redirect and error handling."""

    def __init__(self, payload, status=200, headers=None):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        super().__init__(data)
        self.status = self.code = status
        self.msg = "response"
        self.headers = Message()
        for name, value in (headers or {}).items():
            self.headers[name] = value

    def info(self):
        return self.headers


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.enter_patch(patch.dict(os.environ, {}, clear=True))
        self.requests = []
        self.responses = []

        def receive(handler, request):
            self.requests.append(request)
            self.assertTrue(self.responses, "Unexpected additional remote request")
            response = self.responses.pop(0)
            if isinstance(response, Exception):
                raise response
            return response

        self.enter_patch(patch.object(urllib.request.HTTPSHandler, "https_open", receive))

    def enter_patch(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_catalog_exposes_availability_without_exposing_any_binding(self):
        os.environ.update({
            "OPENAI_API_KEY": "proxy-managed",
            "ANTHROPIC_API_KEY": "sk-ant-local-credential",
            "GEMINI_API_KEY": "broken\r\nInjected: field",
            "GOOGLE_API_KEY": "google-local-credential",
            "DEEPSEEK_API_KEY": " ",
            "DASHSCOPE_API_KEY": "bad\nvalue",
        })
        catalog = providers.list_providers()
        self.assertEqual({p["id"]: p["configured"] for p in catalog}, {
            "local": True, "openai": True, "anthropic": True,
            "gemini": True, "deepseek": False, "qwen": False,
        })
        for provider in catalog:
            self.assertEqual(set(provider), {"id", "name", "configured"})
        self.assertIn({"id": "local", "name": "本地导师", "configured": True}, catalog)
        self.assertNotIn("credential", str(catalog))
        self.assertNotIn("proxy-managed", str(catalog))

    def test_local_feedback_and_unconfigured_services_need_no_connection(self):
        self.assertEqual(providers.coach("local", CONTEXT), {
            "reply": "两块面积一样的纸一定能对齐吗？", "verdict": "neutral",
        })
        for unavailable in ("unrecognized", "openai", "gemini"):
            with self.subTest(provider=unavailable), self.assertRaises(providers.ProviderError):
                providers.coach(unavailable, CONTEXT)
        self.assertFalse(self.requests)

    def test_each_vendor_passes_its_proxy_binding_in_the_correct_header_and_uses_its_output_protocol(self):
        vendor_cases = [
            ("openai", "OPENAI_API_KEY", "https://api.openai.com/v1/chat/completions",
             "authorization", "sk-proxy-example", chat_response(json.dumps(TURN))),
            ("anthropic", "ANTHROPIC_API_KEY", "https://api.anthropic.com/v1/messages",
             "x-api-key", "proxy-managed", {
                 "stop_reason": "tool_use", "content": [
                     {"type": "text", "text": "准备好反馈了。"},
                     {"type": "tool_use", "id": "toolu_1", "name": "coach_turn", "input": TURN},
                 ],
             }),
            ("gemini", "GOOGLE_API_KEY",
             "https://generativelanguage.googleapis.com/v1beta/models/custom-model:generateContent",
             "x-goog-api-key", "placeholder", {
                 "candidates": [{"finishReason": "STOP", "content": {"parts": [
                     {"text": "内部思考", "thought": True}, {"text": json.dumps(TURN)},
                 ]}}],
             }),
            ("deepseek", "DEEPSEEK_API_KEY", "https://api.deepseek.com/chat/completions",
             "authorization", "********", chat_response(json.dumps(TURN))),
            ("qwen", "QWEN_API_KEY", "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
             "authorization", "YOUR_API_KEY_HERE", chat_response("```json\n" + json.dumps(TURN) + "\n```")),
        ]
        for provider, key, url, auth_header, binding, payload in vendor_cases:
            with self.subTest(provider=provider):
                os.environ[key] = binding
                os.environ[provider.upper() + "_MODEL"] = "custom-model"
                self.responses.append(Response(payload))
                self.assertTrue(next(p["configured"] for p in providers.list_providers() if p["id"] == provider))
                self.assertEqual(providers.coach(provider, CONTEXT), TURN)
                req = self.requests[-1]
                self.assertEqual(req.full_url, url)
                headers = {k.lower(): v for k, v in req.header_items()}
                self.assertEqual(headers[auth_header], ("Bearer " if auth_header == "authorization" else "") + binding)
                self.assertEqual(req.get_method(), "POST")
                self.assertGreater(req.timeout, 0)
                self.assertLessEqual(req.timeout, 30)
                body = json.loads(req.data)
                if provider == "gemini":
                    self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
                    self.assertIn("verdict", body["generationConfig"]["responseSchema"]["required"])
                    system = body["systemInstruction"]["parts"][0]["text"]
                    player_message = body["contents"][-1]["parts"][0]["text"]
                    self.assertEqual(body["contents"][-1]["role"], "user")
                else:
                    self.assertEqual(body["model"], "custom-model")
                    self.assertEqual(body["messages"][-1]["role"], "user")
                    player_message = body["messages"][-1]["content"]
                    if provider == "anthropic":
                        self.assertIn("anthropic-version", headers)
                        system = body["system"]
                        self.assertEqual(body["tool_choice"]["name"], body["tools"][0]["name"])
                        self.assertIn("verdict", body["tools"][0]["input_schema"]["required"])
                    else:
                        self.assertEqual(body["messages"][0]["role"], "system")
                        system = body["messages"][0]["content"]
                        self.assertEqual(body["response_format"]["type"],
                                         "json_schema" if provider == "openai" else "json_object")
                self.assertNotIn(binding, str(body))
                self.assertNotIn(CONTEXT["answer"], system)
                self.assertIn(CONTEXT["answer"], player_message)
                self.assertIn(CONTEXT["history"][0]["text"], player_message)
                self.assertIn(CONTEXT["concept"]["boundary"], system + player_message)
                self.assertEqual(json.loads(player_message)["learner_work"], CONTEXT["learner_work"])

    def test_teacher_and_stage_control_the_direction_independently(self):
        os.environ["OPENAI_API_KEY"] = "vendor-credential"
        directions = []
        for stage, teacher in [("explain", "guide"), ("explain", "maker"),
                               ("explain", "scholar"), ("name", "guide")]:
            self.responses.append(Response(chat_response(json.dumps(TURN))))
            providers.coach("openai", dict(CONTEXT, teacher=teacher, stage=stage))
            directions.append(json.loads(self.requests[-1].data)["messages"][0]["content"])
        self.assertEqual(len(set(directions)), 4)

    def test_invalid_verdict_is_regenerated_once_without_replaying_raw_output(self):
        os.environ["DEEPSEEK_API_KEY"] = "vendor-credential"
        self.responses = [
            Response(chat_response('{"reply":"private malformed text","verdict":"yes"}')),
            Response(chat_response(json.dumps(TURN))),
        ]
        self.assertEqual(providers.coach("deepseek", CONTEXT), TURN)
        self.assertEqual(len(self.requests), 2)
        self.assertNotEqual(self.requests[0].data, self.requests[1].data)
        self.assertNotIn(b"private malformed text", self.requests[1].data)
        self.assertLessEqual(self.requests[1].timeout, self.requests[0].timeout)

    def test_repeated_malformed_answers_signal_local_fallback(self):
        os.environ["ANTHROPIC_API_KEY"] = "vendor-credential"
        first = {"content": [{"type": "text", "text": "markdown without JSON"}]}
        self.responses = [Response(first), Response({"content": []})]
        with self.assertRaises(providers.ProviderError):
            providers.coach("anthropic", CONTEXT)
        self.assertEqual(len(self.requests), 2)

    def test_an_unrevealed_term_or_alias_cannot_reach_the_player(self):
        os.environ["OPENAI_API_KEY"] = "vendor-credential"
        bad_replies = ["谜底就是轴 对称。", "答案叫做镜面对称。"]
        for reply in bad_replies:
            self.responses.append(Response(chat_response(json.dumps({"reply": reply, "verdict": "advance"}))))
        with self.assertRaises(providers.ProviderError) as caught:
            providers.coach("openai", dict(CONTEXT, stage="guess"))
        self.assertNotIn("轴对称", str(caught.exception))
        self.assertEqual(len(self.requests), 2)

    def test_name_suggested_by_model_is_repaired_but_players_own_coinage_is_allowed(self):
        os.environ["OPENAI_API_KEY"] = "vendor-credential"
        proposed = {"reply": "我建议叫它“叠合纹”。", "verdict": "advance"}
        accepted = {"reply": "你取的“折合印”里，哪个字让我看出两边必须对齐？", "verdict": "retry"}
        self.responses = [Response(chat_response(json.dumps(t))) for t in (proposed, accepted)]
        result = providers.coach("openai", dict(CONTEXT, stage="name", answer="我给它起名叫折合印。"))
        self.assertEqual(result, accepted)

    def test_wording_rules_are_enforced_and_the_fault_name_is_kept(self):
        os.environ["OPENAI_API_KEY"] = "vendor-credential"
        praised = {"reply": "太棒了！这个说法很完整。", "verdict": "advance", "issue": "none"}
        crowded = {"reply": "面积一样就够吗？那折线挪开呢？", "verdict": "retry", "issue": "too_wide"}
        precise = {"reply": "你说「面积相同」，两块等面积的纸一定能对齐吗？", "verdict": "retry", "issue": "too_wide"}
        self.responses = [Response(chat_response(json.dumps(praised))),
                          Response(chat_response(json.dumps(precise)))]
        self.assertEqual(providers.coach("openai", CONTEXT), precise)
        self.responses = [Response(chat_response(json.dumps(crowded))),
                          Response(chat_response(json.dumps(crowded)))]
        with self.assertRaises(providers.ProviderError):
            providers.coach("openai", CONTEXT)
        system = json.loads(self.requests[-1].data)["messages"][0]["content"]
        self.assertIn("话术规范", system)
        self.assertIn("评审标准", system)
        schema = json.loads(self.requests[-1].data)["response_format"]["json_schema"]["schema"]
        self.assertIn("issue", schema["required"])

    def test_model_setting_cannot_change_gemini_origin(self):
        os.environ.update({"GEMINI_API_KEY": "vendor-credential", "GEMINI_MODEL": "https://other.invalid/x"})
        with self.assertRaises(providers.ProviderError):
            providers.coach("gemini", CONTEXT)
        self.assertFalse(self.requests)

    def test_service_errors_are_sanitized_and_do_not_trigger_paid_retries(self):
        os.environ["OPENAI_API_KEY"] = "vendor-credential"
        for failure in [Response(b"vendor-credential", 401),
                        urllib.error.URLError("vendor-credential"),
                        Response(b"", 302, {"Location": "https://unrelated.invalid/"})]:
            with self.subTest(failure=type(failure).__name__):
                self.requests.clear()
                self.responses = [failure]
                with self.assertRaises(providers.ProviderError) as caught:
                    providers.coach("openai", CONTEXT)
                self.assertNotIn("vendor-credential", str(caught.exception))
                self.assertEqual(len(self.requests), 1)


if __name__ == "__main__":
    unittest.main()
