import sys
import unittest
from pathlib import Path
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
import game


class GameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = game.GameStore(APP / "data")

    def test_private_guess_and_revision_conflict(self):
        start = self.store.create({"category": "physics", "scope": "高中"})
        self.assertIsNone(start["concept"])
        self.assertNotIn("/concepts/", start["visual"]["backdrop"])
        turn = {"revision": 0, "action": "hint"}
        latest = self.store.turn(start["id"], turn)
        with self.assertRaises(game.GameError) as conflict:
            self.store.turn(start["id"], turn)
        self.assertEqual(conflict.exception.status, 409)
        self.assertEqual(self.store.get(start["id"])["turns"], latest["turns"])

    def test_player_and_reference_are_preserved(self):
        start = self.store.create({"category":"general", "conceptId":"gen-mirror", "teacher":"maker"})
        self.assertEqual(start["stage"], "explain")
        def take(**turn):
            return self.store.turn(start["id"], turn)

        own = "光从光滑表面按方向返回，能看出物体的形状。"
        take(text=own)
        take(text="举起衣领，亮铜片里面的衣领也抬起。")
        boundary = take(text="一幅画不会随着眼前人的动作改变。")
        self.assertIn("selfcheck", [item["id"] for item in boundary["actions"]])
        self.assertEqual(take(action="selfcheck")["stage"], "name")
        take(text="返形面")
        self.assertEqual(take(text="面指器物，返形说它留下物体形状。")["stage"], "reflect")
        take(text="地点可以改变，物与像仍须保持对应。")
        card = take(action="finish")["card"]
        self.assertEqual(card["name"], "返形面")
        self.assertEqual(card["explanation"], own)
        self.assertEqual(card["definition"], start["concept"]["definition"])
        self.assertEqual(card["evaluation"], "学习者自查")

    def test_card_quotes_and_scene_inventory_prompt_for_learner_reasoning(self):
        row = self.store.index["gen-mirror"]
        lesson = game.Round(row, "general", row["scope"], "guide", "local")
        lesson.start(True)
        for reference in (row["definition"], "、".join(reversed(row["objects"]))):
            lesson.submit({"text": reference})
            self.assertEqual(lesson.answers, {})

        rule = "从衣领来的光被光滑的表面按方向送回来，人就能看见它的形状。"
        example = row["example"] + "把铜片换成镀银玻璃也行，衣领来的光照样沿对应方向返回。"
        lesson.submit({"text": rule})
        lesson.submit({"text": row["example"]})
        self.assertEqual(lesson.answers, {"mechanism": rule})
        lesson.submit({"text": example})
        lesson.submit({"text": row["boundary"]})
        self.assertNotIn("selfcheck", lesson.actions())
        lesson.submit({"text": "把镀银玻璃换成衣领的照片，原物移开后照片上的衣领仍在。"})
        self.assertIn("selfcheck", lesson.actions())
        self.assertIn(rule, lesson.turns[-1]["text"])
        self.assertEqual(lesson.answers["example"], example)

    def test_online_tutor_tracks_current_rule_through_hints_and_revision(self):
        row = self.store.index["gen-bridge"]
        lesson = game.Round(row, "general", row["scope"], "scholar", "openai")
        lesson.start(True)
        old_rule = "有东西可以把人从一头送到另一头。"
        example = "换成山谷，有一条让人走过去的路也算。"
        revised = "得有结构跨过中间的障碍，把两端接成可以走过去的路。"
        with patch.object(game.providers, "coach") as tutor:
            tutor.return_value = {"reply": "你说出了两端之间的联系。", "verdict": "advance"}
            lesson.submit({"text": old_rule})
            self.assertIn(tutor.return_value["reply"], lesson.turns[-1]["text"])
            tutor.return_value = {"reply": "那你还想说点别的吗？", "verdict": "advance"}
            lesson.submit({"text": example})
            self.assertEqual(lesson.turns[-1]["text"].count("？"), 1)
            self.assertNotIn(tutor.return_value["reply"], lesson.turns[-1]["text"])
            for _ in range(9):
                lesson.submit({"action": "hint"})
            tutor.return_value = {"reply": "渡船也能送人过河，你的说法会把它算进来吗？", "verdict": "retry"}
            lesson.submit({"text": "或许只要能过河就算。"})
            self.assertEqual(lesson.turns[-1]["text"], tutor.return_value["reply"])
            self.assertEqual(tutor.call_args.args[1]["learner_work"],
                             {"mechanism": old_rule, "example": example})
            self.assertIn("revise", lesson.actions())
            lesson.submit({"action": "revise"})
            tutor.return_value = {"reply": "你说清了两端怎样接起来。", "verdict": "advance"}
            lesson.submit({"text": revised})
            self.assertEqual(tutor.call_args.args[1]["learner_work"], {})
            lesson.submit({"text": example})
            note = "你指出了把人载过去和把两端接通的区别。"
            tutor.return_value = {"reply": note, "verdict": "advance"}
            lesson.submit({"text": "改成浮在水上的渡船就不一样了，人留在船上由它带过河。"})
        self.assertEqual(lesson.stage, "name")
        self.assertIn(note, lesson.turns[-1]["text"])
        self.assertIn(revised, lesson.retelling)
        self.assertNotIn(old_rule, lesson.retelling)

    def test_math_comparisons_preserve_the_operator_and_accept_short_relations(self):
        row = self.store.index["math-orthogonal"]
        lesson = game.Round(row, "math", row["scope"], "maker", "local")
        lesson.start(True)
        lesson.submit({"text": "在实内积空间，两个向量的内积等于零。"})
        lesson.submit({"text": "u·v=0"})
        lesson.submit({"text": "u·v≠0"})
        self.assertIn("selfcheck", lesson.actions())
        self.assertEqual(lesson.answers["example"], "u·v=0")
        self.assertEqual(lesson.answers["boundary"], "u·v≠0")

    def test_remote_equivalent_guess_and_fallback(self):
        row = self.store.index["gen-mirror"]
        def round_():
            session = game.Round(row, "general", row["scope"], "scholar", "openai")
            session.start(False)
            return session

        first = round_()
        with patch.object(game.providers, "coach", return_value={"reply":"说的是同一种器具。", "verdict":"advance"}):
            first.submit({"text":"古人照见容貌的铜鉴"})
        self.assertEqual(first.stage, "explain")
        second = round_()
        with patch.object(game.providers, "coach", side_effect=game.providers.ProviderError()):
            second.submit({"text":"一本图册"})
        self.assertEqual(second.stage, "guess")
        self.assertEqual(second.notice, game.FALLBACK_NOTICE)
        self.assertFalse(game.mentions_label(second.turns[-1]["text"], row))
