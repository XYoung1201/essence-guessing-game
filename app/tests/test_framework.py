import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
import framework
import game
import workshop


class FrameworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = game.GameStore(APP / "data")

    def test_every_mode_and_act_states_muscle_hook_and_evidence(self):
        self.assertEqual(set(framework.MODE_FRAMES), set(workshop.MODES))
        for frame in [*map(framework.mode_frame, workshop.MODES), *framework.ACT_FRAMES.values()]:
            self.assertTrue(all(frame[k] for k in ("muscle", "hook", "evidence")))
        mode = self.store.catalog()["modes"][0]
        self.assertTrue(mode["muscle"] and mode["evidence"] and mode["steps"])

    def test_precision_checks_name_the_fault_and_accept_math(self):
        checks = framework.checks_for("boundary")
        fault = framework.first_block("它大概就不一样了", checks)
        self.assertEqual((fault["id"], fault["word"]), ("change", ""))
        fault = framework.first_block("把铜片换成某种画就不算", checks)
        self.assertEqual((fault["id"], fault["word"], fault["issue"]), ("vague", "某种", "blackbox"))
        self.assertIsNone(framework.first_block("u·v≠0", checks))
        limited = framework.checks_for("practice", limit=4)
        self.assertEqual(framework.first_block("五个字太长", limited)["id"], "limit")

    def test_reply_wording_rules(self):
        self.assertEqual(framework.reply_breaks_rules("太棒了！你说得对。", "advance"), "praise")
        self.assertEqual(framework.reply_breaks_rules("换成渡船呢？换成彩虹呢？", "retry"), "questions")
        self.assertEqual(framework.reply_breaks_rules("这就是 prototype 的问题。", "retry"), "latin")
        self.assertEqual(framework.reply_breaks_rules("**注意**这里", "retry"), "markdown")
        self.assertEqual(framework.reply_breaks_rules("长" * 300, "advance"), "too_long")
        self.assertEqual(framework.reply_breaks_rules("你说「pH 变了」，若只调温度会怎样？", "retry", "pH 变了"), "")
        self.assertEqual(framework.reply_breaks_rules("你说的DNA复制，换一种细胞还成立吗？", "retry", "DNA"), "")

    def test_local_explanation_bounces_once_with_a_named_fault_then_moves_on(self):
        row = self.store.index["gen-mirror"]
        lesson = game.Round(row, "general", row["scope"], "guide", "local")
        lesson.start(True)
        public = lesson.public()
        self.assertEqual(public["rubric"]["goal"], "指出起作用的对象，说清它们怎样联系")
        self.assertEqual([r["state"] for r in public["track"][:4]], ["current", "todo", "todo", "optional"])
        self.assertEqual(lesson.turns[-1].get("speaker"), None)
        lesson.submit({"text": "铜片里会出现某种东西之类的"})
        self.assertEqual(lesson.answers, {})
        self.assertEqual(lesson.turns[-1]["tag"], {"tone": "gap", "text": "待补 · 黑盒词"})
        self.assertEqual(lesson.turns[-1]["speaker"], "resident")
        self.assertIn("某种", lesson.turns[-1]["text"])
        lesson.submit({"text": "铜片里会出现某种东西之类的"})
        self.assertIn("mechanism", lesson.answers)
        self.assertEqual(lesson.turns[-1]["tag"]["tone"], "pass")
        self.assertEqual(lesson.public()["track"][0]["state"], "done")
        lesson.submit({"text": "换成镀银玻璃，衣领抬起时里面的衣领也抬起，所以仍算。"})
        lesson.submit({"text": "那样就不算了"})
        self.assertNotIn("boundary", lesson.answers)
        self.assertIn("指明改动哪一处", lesson.turns[-1]["text"])

    def test_guess_stage_exposes_no_rubric_and_no_answer(self):
        start = self.store.create({"category": "general"})
        self.assertIsNone(start["rubric"])
        self.assertTrue(all(not row["text"] for row in start["track"]))
        concept = self.store.sessions[start["id"]].row
        self.assertFalse(game.mentions_label(json.dumps(start, ensure_ascii=False), concept))

    def test_online_retry_carries_the_reviewers_fault_name(self):
        row = self.store.index["gen-bridge"]
        lesson = game.Round(row, "general", row["scope"], "scholar", "openai")
        lesson.start(True)
        reply = {"reply": "你说「送过去」，渡船也送人过河，它算吗？", "verdict": "retry", "issue": "too_wide"}
        with patch.object(game.providers, "coach", return_value=reply) as tutor:
            lesson.submit({"text": "有东西可以把人从一头送到另一头。"})
        self.assertEqual(lesson.turns[-1]["tag"], {"tone": "gap", "text": "待补 · 太宽"})
        self.assertIn("这一步要看到", tutor.call_args.args[1]["objective"])

    def test_practice_bounces_vague_answers_once_except_in_private_forge(self):
        row = self.store.index["gen-mirror"]
        drill = workshop.WorkshopRound("boundary-sprint", row, [row], "全部", "guide", "local")
        drill.start()
        drill.submit({"text": "算，因为它差不多能让人过去"})
        self.assertEqual(drill.entries, [])
        self.assertEqual(drill.turns[-1]["tag"]["text"], "待补 · 黑盒词")
        drill.submit({"text": "算，因为它差不多能让人过去"})
        self.assertEqual(len(drill.entries), 1)
        self.assertEqual(drill.public()["track"][0]["state"], "done")
        forge = workshop.WorkshopRound("private_word", row, [row], "全部", "guide", "local")
        forge.start()
        forge.submit({"text": "一种说不清的感觉，傍晚时会来"})
        self.assertEqual(len(forge.entries), 1)


if __name__ == "__main__":
    unittest.main()
