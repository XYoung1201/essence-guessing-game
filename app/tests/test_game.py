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
