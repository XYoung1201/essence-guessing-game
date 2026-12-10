"""Play the skill's authored quick games, variant stories and four classic modes."""

import random

if __package__:
    from . import framework, providers, workshop_classic, workshop_quick, workshop_variants
    from .game import FALLBACK_NOTICE, GameError, Round, answer_key, turn_input
    from .scenery import illustration
else:
    import framework
    import providers
    import workshop_classic
    import workshop_quick
    import workshop_variants
    from game import FALLBACK_NOTICE, GameError, Round, answer_key, turn_input
    from scenery import illustration

MODES = {**workshop_quick.MODES, **workshop_variants.MODES, **workshop_classic.MODES}
GROUPS = {key: group for group, modes in (("快局", workshop_quick.MODES), ("变体", workshop_variants.MODES),
                                         ("主线练法", workshop_classic.MODES)) for key in modes}


def metadata(key):
    spec = MODES[key]
    return {"id": key, "title": spec["title"], "group": GROUPS[key], "focus": spec["focus"],
            "steps": len(spec["steps"]), **framework.mode_frame(key)}


def catalog():
    return [metadata(key) for key in MODES]


meaningful_length = framework.meaningful_length


class WorkshopRound(Round):
    def __init__(self, key, row, pool, scope, teacher, provider):
        self.key = key
        self.spec = MODES[key]
        category = row["category"] if self.spec.get("uses_concept") or key == "reverse" else "general"
        super().__init__(row, category, scope, teacher, provider)
        self.entries = []
        self.reviewed = []
        self.pending_inquiry = False
        self.inquiries_used = 0
        self.pool = pool
        self.related = []
        if key == "specialty":
            others = [r for r in pool if r["id"] != row["id"]]
            if len(others) < 2:
                raise GameError("专场需要所选范围内至少三个不同概念。")
            self.related = random.SystemRandom().sample(others, 2)

    @property
    def step(self):
        return len(self.entries)

    @property
    def steps(self):
        return self.spec["steps"]

    def hidden_terms(self):
        return self.spec.get("secret", ()) if self.step < self.spec.get("reveal_at", len(self.steps)) else ()

    def render(self, template):
        values = {"last": self.entries[-1] if self.entries else ""}
        values.update({f"a{i}": answer for i, answer in enumerate(self.entries, 1)})
        if self.spec.get("uses_concept"):
            for i, row in enumerate([self.row, *self.related], 1):
                for field in ("term", "scene", "definition", "example", "boundary"):
                    values[field + (str(i) if i > 1 else "")] = row[field]
        if "{guess}" in template:
            values["guess"] = workshop_classic.reverse_guess(self.pool, self.entries[:2])
        if "{first_hinge}" in template or "{second_hinge}" in template:
            values.update(workshop_classic.chain_hinges(self.entries, self.row))
        if "{reply}" in template:
            choices = self.spec["probe_answers"]
            preceding = next(i for i in reversed(self.spec["probe_steps"]) if i < self.step)
            values["reply"] = next(response for word, response in choices.items() if word in self.entries[preceding])
        if "{loophole}" in template:
            options = self.spec["loopholes"][self.step]
            # Only the explicit ban lists govern the resident's available vocabulary.
            banned = self.entries[0]
            if self.step >= 4:
                banned += "、" + self.entries[3]
            if self.step >= 5:
                banned += "、" + self.entries[4]
            values["loophole"] = next(response for terms, response in options if all(t not in banned for t in terms))
        return template.format_map(values)

    def current_checks(self):
        if self.pending_inquiry or self.step >= len(self.steps):
            return []
        question = self.steps[self.step][1]
        limit = self.spec.get("answer_limits", {}).get(self.step)
        asks = any(word in question for word in ("理由", "根据", "为什么", "凭什么"))
        checks = framework.checks_for("practice", limit=limit, asks_reason=asks)
        if self.key == "private_word":
            # A feeling that is still hard to name may honestly be described as vague.
            checks = [c for c in checks if c["id"] != "vague"]
        return checks

    def track(self):
        rows = []
        for i, (label, *_rest) in enumerate(self.steps):
            text = self.entries[i] if i < self.step else ""
            state = "done" if text else "current" if i == self.step and self.stage != "done" else "todo"
            rows.append({"id": str(i), "act": "", "label": label, "goal": "", "text": text, "state": state})
        return rows

    def rubric(self):
        checks = self.current_checks()
        return {"goal": self.spec["focus"], "checks": framework.public_checks(checks)} if checks else None

    def start(self, known=False):
        self.change_stage("practice")
        if self.provider == "local":
            self.notice = "本地导师使用情境题引导练习。收卡前可回看自己的依据，也可退回修改。"
        self.prompt(self.render(self.steps[0][1]))

    def visual(self):
        if self.spec.get("uses_concept"):
            return illustration(self.category, self.row, revealed=True)
        return illustration(self.category, {"scene": self.spec["scene"]})

    def actions(self):
        if self.stage == "done":
            return {}
        if self.pending_inquiry:
            return {"cancel": "回到原题", "finish": "提前收卡"}
        result = {"hint": "给我一点提示"} if self.step < len(self.steps) else {}
        if ("inquiries" in self.spec and self.spec.get("inquiry_step", 0) <= self.step
                < self.spec["reveal_at"] and self.inquiries_used < 3):
            result["inquire"] = f"试场景 · 还可问{3 - self.inquiries_used}次"
        if self.step:
            result["revise"] = "修改上一答"
        result["finish"] = "核对并收卡" if self.step == len(self.steps) else "提前收卡"
        return result

    def public(self):
        info = metadata(self.key)
        total = len(self.steps)
        info.update(step=min(self.step + 1, total), total=total,
                    label=self.steps[self.step][0] if self.step < total else "回看练习")
        return {"id": self.id, "revision": self.revision, "stage": self.stage, "teacher": self.teacher,
                "category": self.category, "scope": self.scope, "provider": self.provider,
                "scene": self.render(self.spec["scene"]), "visual": self.visual(), "concept": None, "mode": info,
                "turns": list(self.turns), "actions": [{"id": k, "label": v} for k, v in self.actions().items()],
                "card": self.card, "notice": self.notice, "track": self.track(), "rubric": self.rubric(),
                "frame": framework.mode_frame(self.key)}

    def feedback(self, text, goal, hint, exercise):
        if self.provider == "local":
            return None
        work = {f"{i + 1} {self.steps[i][0]}": a for i, a in enumerate(self.entries)}
        private_card = self.row if self.spec.get("uses_concept") else {}
        context = {"stage": "practice", "teacher": self.teacher, "concept": private_card,
                   "objective": goal, "reference_reply": hint, "answer": text,
                   "history": list(self.turns)[:-1], "learner_work": work,
                   "exercise": {"mode": self.spec["title"], "question": exercise},
                   "hidden_terms": self.hidden_terms()}
        try:
            return providers.coach(self.provider, context)
        except providers.ProviderError:
            self.notice = FALLBACK_NOTICE
            return None

    def prompt_current(self, result=None, tag=None):
        if self.step < len(self.steps):
            next_prompt = self.render(self.steps[self.step][1])
        else:
            next_prompt = self.render(self.spec["closing"]) + "\n可以回看自己的回答，改好后收卡。"
            tag = self.tag("pass", f"{len(self.steps)} 步走完 · 可回看收卡")
        self.prompt(self.followup(result, next_prompt), tag=tag)

    def answer_inquiry(self, text):
        self.pending_inquiry = False
        self.inquiries_used += 1
        response = next((s for word, s in self.spec["inquiries"].items() if word in text), None)
        if response is None:
            evidence = " ".join(self.spec["inquiries"].values())
            result = self.feedback(text, "这是学习者自举的场景。依据这些已裁过的情形判断圈内、圈外或信息不足，给一个理由，守住谜底。"
                                   + evidence, "", self.render(self.steps[self.step][1]))
            response = result["reply"] if result else "这条新例要由你自查。找一张最像的圈内牌和一张圈外牌，看看谁的处境发生了同样的改变。"
        self.prompt(response + "\n" + self.render(self.steps[self.step][1]))

    def answer_step(self, text):
        if self.step >= len(self.steps):
            self.prompt_current()
            return
        index = self.step
        label, question, hint, goal = self.steps[index]
        limit = self.spec.get("answer_limits", {}).get(index)
        length = meaningful_length(text)
        if limit and length > limit:
            self.prompt(f"「{label}」限 {limit} 字，你现在写了 {length} 字。想保住哪条区别？可以换一种更短的说法。",
                        tag=self.tag("gap", f"超出 {length - limit} 字"))
            return
        prompt, tip = self.render(question), self.render(hint)
        if not length or text in {"不知道", "给我答案", "我不会"} or answer_key(text) in {answer_key(prompt), answer_key(tip)}:
            self.prompt(tip)
            return
        probe_steps = self.spec.get("probe_steps", ())
        if index in probe_steps:
            choices = self.spec["probe_answers"]
            picked = [k for k in choices if k in text]
            if len(picked) != 1:
                self.prompt(self.spec.get("probe_fallback", tip))
                return
            if any(picked[0] in self.entries[i] for i in probe_steps if i < index):
                self.prompt("这个场景已经问过，使节的回答记在前面。换一个情形，试试你的猜想能不能把两次回应连起来。")
                return
        fault = framework.first_block(text, self.current_checks())
        if fault and fault["id"] != "limit" and index not in self.bounced and self.provider == "local":
            self.bounced.add(index)
            self.prompt(self.fault_message(fault) + "\n" + prompt, tag=self.fault_tag(fault))
            return
        goal = self.render(goal) + " " + framework.review_brief(self.current_checks())
        result = self.feedback(text, goal, tip, prompt)
        if result and result["verdict"] != "advance":
            self.prompt(result["reply"], tag=self.result_tag(result))
            return
        self.entries.append(text)
        self.reviewed.append(bool(result))
        self.prompt_current(result, self.tag("pass", ("已收下 · " if result else "已记下 · ") + label))

    def finish(self):
        full = self.step == len(self.steps)
        idx = self.spec.get("card_step")
        name = self.entries[idx] if idx is not None and idx < self.step else ""
        if name == "按日常说法":
            name = ""
        practice = [{"label": self.steps[i][0], "text": answer} for i, answer in enumerate(self.entries)]
        closing = self.render(self.spec["closing"]) if full else ""
        topic = self.spec.get("topic", self.spec["title"])
        if self.spec.get("uses_concept"):
            topic = "、".join(r["term"] for r in [self.row, *self.related])
        elif self.key == "reverse" and self.step >= 3:
            topic = self.entries[2]
        self.card = {"mode": metadata(self.key), "title": self.spec["title"],
                     "term": self.render(topic) if self.spec.get("topic") and full else topic if full else self.spec["title"],
                     "name": name, "practice": practice, "partial": not full, "transfer": closing,
                     "evaluation": ("在线导师复核" if all(self.reviewed) else "学习者自查") if full else "本局随记"}
        milestones = self.spec.get("milestones", {})
        if milestones:
            self.card["milestones"] = [{"island": island, "name": self.entries[i]}
                                       for i, island in milestones.items() if i < self.step]
        self.change_stage("done")
        self.prompt("这次留下的判断和修改已收入航行手记。")

    def submit(self, data):
        text, action = turn_input(data, self.revision, self.stage)
        actions = self.actions()
        if text:
            shortcut = {"收": "finish", "收卡": "finish", "提示": "hint", "试场景": "inquire",
                        "修改上一答": "revise", "回到原题": "cancel"}.get(text)
            if shortcut in actions:
                action = shortcut
        if action and action not in actions:
            raise GameError("这一步无法执行这个动作。", 409)
        self.say("user", text or actions[action])
        if self.provider != "local":
            self.notice = ""
        if action == "finish":
            self.finish()
        elif action == "hint":
            self.prompt(self.render(self.steps[self.step][2]), tag=self.tag("hint", "锦囊"))
        elif action == "revise":
            self.entries.pop()
            self.reviewed.pop()
            self.bounced.discard(self.step)
            self.prompt_current()
        elif action == "inquire":
            self.pending_inquiry = True
            self.prompt("把你想拿来试的场景讲给守门人听。")
        elif action == "cancel":
            self.pending_inquiry = False
            self.prompt_current()
        elif text == "口令":
            self.prompt("可以说「提示」「修改上一答」或「收」。当前可用的动作也在输入框下方。")
        elif self.pending_inquiry:
            self.answer_inquiry(text)
        else:
            self.answer_step(text)
        self.revision += 1
