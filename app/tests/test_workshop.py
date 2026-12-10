import json
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from app import game, providers, workshop


DATA = Path(__file__).resolve().parents[1] / "data"


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.store = game.GameStore(DATA)

    def test_every_published_mode_runs_all_its_turns_and_archives_learner_evidence(self):
        modes = self.store.catalog()["modes"]
        self.assertEqual(Counter(m["group"] for m in modes), {"快局": 12, "变体": 10, "主线练法": 4})
        self.assertEqual(len({m["id"] for m in modes}), len(modes))
        for mode in modes:
            with self.subTest(mode=mode["title"]):
                session = self.store.create({"mode": mode["id"], "category": "math", "scope": "初中"})
                spec = workshop.MODES[mode["id"]]
                answers = []
                self.assertEqual(session["stage"], "practice")
                self.assertIsNone(session["concept"])
                for i, (label, _, _, _) in enumerate(spec["steps"]):
                    self.assertEqual(session["mode"]["label"], label)
                    self.assertEqual(session["mode"]["step"], i + 1)
                    if i < spec.get("reveal_at", 0):
                        public = json.dumps(session, ensure_ascii=False).casefold()
                        for secret in spec["secret"]:
                            self.assertNotIn(secret.casefold(), public)
                    hinted = self.store.turn(session["id"], {"action": "hint", "revision": session["revision"]})
                    self.assertEqual(hinted["mode"]["step"], session["mode"]["step"])
                    if i in spec.get("probe_steps", ()):
                        answer = list(spec["probe_answers"])[i % len(spec["probe_answers"])]
                    elif i in spec.get("answer_limits", {}):
                        answer = "映" + str(i)
                    else:
                        answer = f"第{i + 1}次检验，只改动一个条件来判断两例的关系。"
                    answers.append(answer)
                    session = self.store.turn(session["id"], {"text": answer, "revision": hinted["revision"]})
                self.assertEqual(session["mode"]["label"], "回看练习")
                card = self.store.turn(session["id"], {"action": "finish"})["card"]
                self.assertFalse(card["partial"])
                self.assertEqual(card["mode"]["id"], mode["id"])
                self.assertEqual(card["practice"], [{"label": s[0], "text": a} for s, a in zip(spec["steps"], answers)])
                self.assertTrue(card["transfer"])

    def test_secret_is_withheld_on_early_finish_and_in_remote_feedback(self):
        state = self.store.create({"mode": "foreign_treasure"})
        closed = self.store.turn(state["id"], {"text": "收"})
        self.assertTrue(closed["card"]["partial"])
        self.assertNotIn("sobremesa", json.dumps(closed).lower())
        row = self.store.index["gen-mirror"]
        lesson = workshop.WorkshopRound("foreign_treasure", row, [row], "全部", "guide", "openai")
        lesson.start()
        with patch.object(providers, "coach", return_value={"reply": "你找到了用餐之后的共同动作。", "verdict": "advance"}) as tutor:
            lesson.submit({"text": "他们吃完饭仍愿意留下来相聚。"})
        ctx = tutor.call_args.args[1]
        self.assertIn("sobremesa", ctx["hidden_terms"])
        self.assertIn("三幅", ctx["exercise"]["question"])
        with self.assertRaises(providers._InvalidTurn):
            providers._parse_turn({"reply": "这个词是 sobremesa。", "verdict": "advance"}, ctx, "unused-key")

    def test_compression_limit_revision_and_stale_submission(self):
        mode = next(k for k, s in workshop.MODES.items() if s["title"] == "限字压缩")
        snap = self.store.create({"mode": mode})
        sid = snap["id"]
        spec = workshop.MODES[mode]
        first_limit = min(spec["answer_limits"])
        for i in range(first_limit):
            self.store.turn(sid, {"text": f"我想先留下第{i}个关系，其他细节以后再比较。"})
        original = self.store.get(sid)
        maximum = spec["answer_limits"][first_limit]
        retry = self.store.turn(sid, {"text": "过" * (maximum + 1), "revision": original["revision"]})
        self.assertEqual(retry["mode"]["step"], original["mode"]["step"])
        self.assertIn(str(maximum), retry["turns"][-1]["text"])
        with self.assertRaises(game.GameError) as stale:
            self.store.turn(sid, {"text": "重发", "revision": original["revision"]})
        self.assertEqual(stale.exception.status, 409)
        self.store.turn(sid, {"text": "简洁的第一版"})
        back = self.store.turn(sid, {"action": "revise"})
        self.assertEqual(back["mode"]["step"], original["mode"]["step"])
        self.store.turn(sid, {"text": "由自己修过的关系"})
        closed = self.store.turn(sid, {"text": "收"})
        self.assertEqual(closed["card"]["practice"][-1]["text"], "由自己修过的关系")
        self.assertTrue(closed["card"]["partial"])

    def test_inquiries_return_to_the_same_hidden_step_and_are_limited(self):
        state = self.store.create({"mode": "inside-outside"})
        sid = state["id"]
        for _ in range(3):
            self.store.turn(sid, {"action": "inquire"})
            reply = self.store.turn(sid, {"text": "装没看见"})
            self.assertEqual(reply["mode"]["step"], 1)
            self.assertIn("圈外", reply["turns"][-1]["text"])
        self.assertNotIn("inquire", {a["id"] for a in self.store.get(sid)["actions"]})
        self.assertEqual(self.store.turn(sid, {"text": "收"})["card"]["practice"], [])
