"""Authoritative, in-memory four-act concept game."""

from __future__ import annotations

import json
import re
import secrets
import threading
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

if __package__:
    from . import framework, protocol_play, providers
    from .scenery import illustration
else:
    import framework
    import protocol_play
    import providers
    from scenery import illustration


REGIONS = {
    "general": ("日常词语", "雾灯港"),
    "physics": ("物理", "星潮观测站"),
    "math": ("数学", "无尽回廊"),
    "chemistry": ("化学", "琉光工坊"),
    "biology": ("生物", "翡翠温室"),
}
TEACHERS = {"guide": "岚舟", "scholar": "观澜", "maker": "星野"}
OPENINGS = {
    "guide": "先听一句，想到什么就猜。",
    "scholar": "留意这句话适用于哪些东西。",
    "maker": "把这句话变成脑海里的小场景。",
}
EXPLANATION_PROMPTS = {
    "guide": "就拿眼前这件事讲给我听吧。",
    "scholar": "我想带着你的说法去辨认另一件很像的事。",
    "maker": "让我照着你的说法在这里试一遍。",
}
RELATION_QUESTIONS = {
    "math": "挑出这里要一起看的量、图形或对象。它们满足什么关系时，你就能作出判断？",
    "性质词": "找一样你能亲自观察的东西。把它和什么放在一起比较，最容易觉察你说的差别？",
    "关系词": "把有关的人或事物放进同一件事里。他们之间得有怎样的联系，我才认得出来？",
    "文化概念": "挑一次岛民也能遇上的事。大家按什么约定去做或理解，它才有这层意思？",
}
HINTS = {
    "mechanism": (
        "从眼前挑出最有用的两样东西或条件。我得把它们怎样联系起来看？",
        "想想一个容易认错的情形。要分清它们，你得看哪一处的关系或差别？",
        "可以先接半句话试试。“当……时，我看……就能判断。”空白处由你来填。",
    ),
    "example": (
        "沿用眼前的例子也行。只换一处细节，还有什么让你认得出它？",
        "试试换个人、换个地方或换种写法。你刚才的哪条理由依然管用？",
        "先说“我把……换成……”，再接上“我仍然这样判，因为……”。",
    ),
    "boundary": (
        "留住上一个例子的大部分细节。只动哪一处，最能考验你的说法？",
        "把改动前后并排看。你原先的理由到了哪一步就不够用了？",
        "可以试着接一句。“原来……，现在只改了……，所以我的判断……。”",
    ),
    "name": (
        "先定落脚点。你要起名的是一件东西、一个动作，还是一种关系？",
        "从解释里只留一个区分近邻的特点，把它和刚才的落脚点拼起来。",
        "读一遍你手里的几个字。陌生人凭字面会把哪一种近邻也算进来？",
    ),
    "reflect": (
        "找一个这局没见过的例子。在那里，你会用哪条关系作判断？",
        "想一想什么观察会让你改口。它碰到了你那条理由的哪一处？",
    ),
}
EXPLANATION_OBJECTIVES = {
    "mechanism": "只评拆解。玩家有没有指出相关的对象、量、角色或体验，并说清怎样联系或区分它们？"
                 "能据此初步判断即可。只报名称、列零件或重说结果时，从他的话里选一处，请他把联系补上。",
    "example": "只评保留关系的正例。在玩家自己的规则下，换过表面细节的例子为何仍成立？"
               "可以承接前文、一笔说清。若只报另一个名称，问原有的哪一条关系还在。",
    "boundary": "只评边界。把玩家的正例和眼前的近邻配成一对，查明哪处差别足以改变这一次判断，以及理由。"
                "接受合理的程度变化或有根据的拿不准。如果两处同时改变而无法辨别依据，只追问其中一处。"
                "若反例推翻了玩家的规则，请他修改那一条，接受明确缩小适用范围的修正。",
}
VARIATION_QUESTION = "换掉例子里一处显眼的细节，给我一个仍然算的例子。你凭什么认出它？"
BOUNDARY_QUESTION = "沿用你刚举的例子，其余尽量照旧。只改哪一处，你就会改判或开始拿不准？说说理由。"
LOCAL_NOTICE = "本地导师用词卡组织追问。请对照正例和边界，自行核对解释。"
FALLBACK_NOTICE = "在线导师暂时未能回答，本回合由本地导师接续，请自行核对解释。"
PUBLIC_CONCEPT = ("id", "term", "definition", "example", "boundary", "model", "objects")
SUBSTEPS = ("mechanism", "example", "boundary")
MAX_TEXT = 1600
SESSION_TTL = 6 * 60 * 60
SESSION_LIMIT = 512


class GameError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def answer_key(value):
    # A sign, exponent or capital letter can be the entire difference between two cases.
    return " ".join(unicodedata.normalize("NFC", value).split()).rstrip("。")


def labels(row):
    return (row["term"], *row.get("aliases", []))


def mentions_label(text, row):
    compact = normalized(text)
    for label in labels(row):
        word = normalized(label)
        if not word:
            continue
        if word.isascii():
            if re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", unicodedata.normalize("NFKC", text).casefold()):
                return True
        elif word in compact:
            return True
    return False


def is_guess(text, row):
    guess = normalized(text)
    forms = {guess}
    for prefix in ("我猜这个词是", "这个词应该是", "答案应该是", "我猜应该是", "我猜是", "我想是", "我猜", "我觉得是", "答案是", "应该是", "可能是", "会不会是", "是不是", "是"):
        if guess.startswith(prefix):
            forms.add(guess[len(prefix):])
    forms.update(form[:-1] for form in tuple(forms) if form.endswith(("吗", "吧", "呢")))
    return any(normalized(label) in forms for label in labels(row))


def input_string(data, key, default="", limit=96):
    value = data.get(key, default)
    if not isinstance(value, str) or len(value) > limit:
        raise GameError("输入格式有误，或文字超过了长度限制。")
    if any(unicodedata.category(c) in ("Cc", "Cs") and c not in "\n\r\t" for c in value):
        raise GameError("文字中含有无法读取的字符。")
    return value.strip()


def substantive(text):
    compact = normalized(text)
    short_relation = len(compact) >= 2 and any(unicodedata.category(c) == "Sm" for c in text)
    return ((short_relation or (len(compact) >= 3 and len(set(compact)) >= 2))
            and compact not in {"不知道", "我不知道", "不清楚", "不知道啊", "想不出来",
                                "随便写写", "跳过吧", "我不会", "给我答案", "无所谓"})


def turn_input(data, revision, stage):
    if set(data) - {"text", "action", "revision"}:
        raise GameError("回合请求中含有无法识别的字段。")
    if "revision" in data:
        version = data["revision"]
        if type(version) is not int or version < 0:
            raise GameError("回合版本有误。")
        if version != revision:
            raise GameError("这一局已有新的回复，请重新打开当前对话。", 409)
    if stage == "done":
        raise GameError("本局已经收卡。", 409)
    text = input_string(data, "text", limit=MAX_TEXT)
    action = input_string(data, "action", limit=30)
    if bool(text) == bool(action):
        raise GameError("请提交一句话，或选一个当前动作。")
    return text, action


@dataclass
class Round:
    row: dict
    category: str
    scope: str
    teacher: str
    provider: str
    id: str = field(default_factory=lambda: secrets.token_urlsafe(20))
    stage: str = "guess"
    revision: int = 0
    turns: deque = field(default_factory=lambda: deque(maxlen=96))
    clues: list = field(default_factory=list)
    clues_given: int = 1
    hint_count: int = 0
    answers: dict = field(default_factory=dict)
    needs_selfcheck: bool = False
    name: str = ""
    rationale: str = ""
    reflections: list = field(default_factory=list)
    card: dict | None = None
    notice: str = ""
    retelling: str = ""
    family_index: int | None = None
    in_character: bool = True
    brief: bool = False
    difficulty: int = 0
    prediction: str = ""
    seal: str = ""
    waiting_for_seal: bool = False
    used_fallback: bool = False
    calibration: dict = field(default_factory=dict)
    checked: bool = False
    bounced: set = field(default_factory=set)
    last_active: float = field(default_factory=time.monotonic)
    lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def say(self, role, text, **extra):
        self.turns.append({"role": role, "text": text, **{k: v for k, v in extra.items() if v}})

    def prompt(self, text, tag=None, speaker=None):
        if speaker is None and self.stage == "explain" and self.in_character:
            speaker = "resident"
        self.say("teacher", text, tag=tag, speaker=speaker if speaker == "resident" else None)

    @staticmethod
    def tag(tone, text):
        return {"tone": tone, "text": text}

    def fault_tag(self, fault):
        return self.tag("gap", "待补 · " + (framework.ISSUES.get(fault.get("issue"), "") or fault["label"]))

    @staticmethod
    def fault_message(fault):
        word = fault.get("word", "")
        tip = fault["tip"].format(word=word)
        if fault["id"] == "vague":
            return f"「{word}」听着像在解释，可我看不见里面怎样运转。{tip}"
        if fault["id"] == "lost":
            return f"「{word}」正是岛上失去的说法。{tip}"
        if fault["id"] == "limit":
            return tip
        return f"还差一处：{fault['label']}。{tip}"

    def current_part(self):
        if self.waiting_for_seal:
            return "seal"
        if self.stage == "explain":
            return SUBSTEPS[len(self.answers)] if len(self.answers) < len(SUBSTEPS) else "seal"
        if self.stage == "name":
            return "rationale" if self.name else "name"
        if self.stage == "reflect":
            return "insight" if self.reflections else "transfer"
        return ""

    def current_checks(self):
        part = self.current_part()
        if part in ("mechanism", "example", "boundary", "name", "rationale"):
            return framework.checks_for(part, lost=labels(self.row), objects=self.row["objects"])
        if part in ("transfer", "insight"):
            return framework.checks_for("reflect")
        return []

    def track(self):
        values = {**self.answers, "seal": self.seal, "name": self.name, "rationale": self.rationale,
                  "transfer": self.reflections[0] if self.reflections else "",
                  "insight": self.reflections[1] if len(self.reflections) > 1 else ""}
        current = self.current_part() if self.stage != "done" else ""
        rows = []
        for key, act, label, goal in framework.MAIN_TRACK:
            text = values.get(key, "")
            state = "done" if text else "current" if key == current else "optional" if key == "seal" else "todo"
            rows.append({"id": key, "act": act, "label": label, "goal": goal, "text": text, "state": state})
        return rows

    def rubric(self):
        checks = self.current_checks()
        if not checks:
            return None
        goal = next((g for k, _, _, g in framework.MAIN_TRACK if k == self.current_part()), "")
        return {"goal": goal, "checks": framework.public_checks(checks)}

    def change_stage(self, stage):
        self.stage = stage
        self.hint_count = 0

    def visual(self):
        if self.stage == "guess":
            # Catalogue entries are searchable. A unique scene title or variation
            # would identify the private card even without an explicit concept ID.
            return illustration(self.category, {"scene": REGIONS[self.category][1]}, revealed=False)
        visual = illustration(self.category, self.row, revealed=True)
        if self.family_index is not None:
            visual["residentName"] = protocol_play.ISLANDS[self.family_index][2]
        return visual

    def actions(self):
        if self.waiting_for_seal:
            return {"cancel": "回到原来的问题"}
        if self.stage == "guess":
            return {"hint": "再给一条线索", "reveal": "揭晓谜底"}
        if self.stage == "explain":
            if len(self.answers) == len(SUBSTEPS):
                result = {"selfcheck": "已对照，自查完成", "revise": "我想修改解释"}
                if not self.seal:
                    result["seal"] = "试一次预测"
                return result
            result = {"hint": "给我一点提示"}
            if self.answers:
                result["revise"] = "我想修改解释"
            return result
        if self.stage == "name":
            result = {"hint": "给我命名提示"}
            if self.name:
                result["revise"] = "重新起名"
            elif len(self.answers) == len(SUBSTEPS) and not self.seal:
                result["seal"] = "试一次预测"
            return result
        if self.stage == "reflect":
            result = {"hint": "给我一点提示"}
            if self.reflections:
                result["finish"] = "收下本质卡"
            return result
        return {}

    def public(self):
        revealed = self.stage != "guess"
        calibration_slot = None
        if self.stage == "explain" and not self.answers:
            calibration_slot = "before"
        elif self.stage == "reflect":
            calibration_slot = "after"
        return {
            "id": self.id, "revision": self.revision, "stage": self.stage,
            "teacher": self.teacher, "category": self.category, "scope": self.row["scope"] if revealed else self.scope,
            "provider": self.provider, "scene": self.row["scene"] if revealed else REGIONS[self.category][1],
            "visual": self.visual(), "turns": list(self.turns),
            "actions": [{"id": key, "label": val} for key, val in self.actions().items()],
            "concept": {k: self.row[k] for k in PUBLIC_CONCEPT} if revealed else None,
            "card": self.card, "notice": self.notice,
            "calibrationSlot": calibration_slot, "calibration": self.calibration.copy(),
            "track": self.track(), "rubric": self.rubric(),
            "frame": framework.ACT_FRAMES.get(self.stage),
        }

    def start(self, known):
        if self.provider == "local":
            self.notice = LOCAL_NOTICE
        self.family_index = next((i for i, terms in enumerate(protocol_play.FAMILY_TERMS)
                                  if self.row["term"] in terms.split()), None)
        if known:
            self.enter_explanation("你选择了")
            return
        self.clues = self.build_clues()
        opening = OPENINGS[self.teacher]
        opening += protocol_play.DISCOVERY
        first = self.clues[0]
        self.prompt(first if mentions_label(opening, self.row) else opening + "\n" + first)

    def build_clues(self):
        row = self.row
        objects = "、".join(row["objects"])
        candidates = (row["clue"], f"把{objects}放进一个场景里，留意它们之间的联系。",
                      row["example"], row["boundary"])
        clues = [line for line in candidates if not mentions_label(line, row)]
        if not clues:
            clues.append("留心前后的差别。你想到哪个词？")
        return clues

    def next_clue(self, guessed=False):
        if self.clues_given < len(self.clues):
            line = self.clues[self.clues_given]
            self.clues_given += 1
            if guessed:
                lead = "再把你的猜想和这条细节对一对。"
                if not mentions_label(lead, self.row):
                    line = lead + "\n" + line
            self.prompt(line, tag=self.tag("note", f"线索 {self.clues_given} / {len(self.clues)}"))
            return
        else:
            line = "这几条线索都已翻开。你想再猜一次，还是揭晓？"
            if mentions_label(line, self.row):
                line = self.clues[-1]
        self.prompt(line)

    def enter_explanation(self, intro):
        replay = ""
        if self.stage == "guess" and self.clues:
            clue = self.clues[self.clues_given - 1]
            replay = f"回看「{clue}」：词卡里的情形是「{self.row['example']}」。"
            if self.prediction:
                replay += f"你封存的预测是「{self.prediction}」。"
        self.change_stage("explain")
        row = self.row
        objects = "、".join(row["objects"][:3])
        level = "也可先报「把握 1」到「把握 5」。"
        if self.brief:
            self.prompt(f"{intro}「{row['term']}」。{replay} {self.relation_question()}", speaker="host")
            return
        if self.in_character:
            if self.family_index is None:
                name = self.visual()["residentName"]
                voice = f"{name}把灯移近：「{EXPLANATION_PROMPTS[self.teacher]}」我认得{objects}。"
            else:
                island, family, name, phrase, vocab = protocol_play.ISLANDS[self.family_index]
                voice = f"{island}的{family}派来了{name}：「{phrase}」他们能用的说法有{vocab}。"
            setting = f"{row['scene']}里传来翻页声。{voice}\n{row['example']}下一班人还要辨认同样的事，得给他们留下可照做的判断依据。"
        else:
            setting = f"请围绕这件具体的事展开解释：{row['example']}"
        lead = f"{intro}「{row['term']}」。{replay}"
        self.prompt(f"{lead}\n{setting}\n{level}{protocol_play.DISCOVERY}\n{self.relation_question()}",
                    tag=self.tag("note", "第二幕 · 先拆解"), speaker="host")

    def relation_question(self):
        if self.difficulty > 0:
            return "若两种说法都解释得了眼前这件事，观察哪一处才能分开它们？"
        if self.difficulty < 0:
            return f"先看「{self.row['objects'][0]}」。从它身上能看出哪一处变化或联系？"
        topic = self.row["scope"] if self.category == "general" else self.category
        return RELATION_QUESTIONS.get(topic, "先挑出这里起作用的人、事物或条件。它们怎样联系起来，能让我认出眼前的情形？")

    def coached(self, text, objective, fallback):
        if self.provider == "local":
            return None
        if self.stage != "guess" and self.family_index is not None and self.in_character:
            island, family, name, phrase, vocab = protocol_play.ISLANDS[self.family_index]
            objective += f" 你是{island}的{name}，沿用{family}的说法：{vocab}。"
        if not self.in_character:
            objective += " 用主持人的声音直接问，不扮演居民。"
        if self.brief:
            objective += " 只给一句简短反馈。"
        objective += " " + framework.review_brief(self.current_checks())
        context = {"stage": self.stage, "teacher": self.teacher, "concept": self.row,
                   "history": list(self.turns)[:-1], "answer": text,
                   "learner_work": self.answers.copy(),
                   "objective": objective, "reference_reply": fallback}
        try:
            return providers.coach(self.provider, context)
        except providers.ProviderError:
            self.used_fallback = True
            self.notice = FALLBACK_NOTICE
            return None

    def do_action(self, action):
        if action == "seal":
            self.waiting_for_seal = True
            self.prompt("岛民把模型停在改变之前。挑一处还没试过的条件，只动这一处。照你的规则，你预计会观察到什么？")
        elif action == "cancel":
            self.waiting_for_seal = False
            self.prompt(self.current_question())
        elif action == "reveal":
            self.enter_explanation("谜底揭晓。刚才的线索指向")
        elif action == "hint":
            if self.stage == "guess":
                self.next_clue()
            else:
                part = SUBSTEPS[len(self.answers)] if self.stage == "explain" else self.stage
                hints = HINTS[part]
                level = min(self.hint_count, len(hints) - 1)
                self.prompt(hints[level], tag=self.tag("hint", f"锦囊 {level + 1} / {len(hints)}"))
                self.hint_count += 1
        elif action == "selfcheck":
            self.checked = True
            self.enter_naming()
        elif action == "revise":
            if self.stage == "name":
                self.name = ""
                self.prompt("把刚才那个名字暂且搁下。你现在想留下哪几个字？")
            else:
                self.answers.clear()
                self.bounced.clear()
                self.seal = ""
                self.needs_selfcheck = False
                self.checked = False
                self.hint_count = 0
                self.prompt("把刚才经不起检验的那一处改进你的说法里。" + self.relation_question())
        elif action == "finish":
            self.finish()

    def explain(self, text):
        if len(self.answers) == len(SUBSTEPS):
            self.prompt("对照刚才的两种情形，再看自己的解释。需要调整就点「我想修改解释」，核对完可以继续命名。")
            return
        part = SUBSTEPS[len(self.answers)]
        answer = answer_key(text)
        references = ("clue", "definition", "example", "boundary")
        if any(answer == answer_key(self.row[key]) for key in references):
            question = self.relation_question() if part == "mechanism" else HINTS[part][0]
            self.prompt("词卡里也有这句话。我想听听你怎样用它。" + question)
            return
        if part == "mechanism" and mentions_label(text, self.row):
            self.prompt("你刚用了岛上失去的那个词。遮住它和它的近义词，能从眼前发生的事重新讲一次吗？")
            return
        if part == "mechanism":
            items = [s.strip() for s in re.split(r"[、，,；;\s]+", answer) if s.strip()]
            if items and all(s in self.row["objects"] for s in items):
                self.prompt("我找到了你指出的东西。" + self.relation_question())
                return
        if not substantive(text) or any(answer == answer_key(v) for v in self.answers.values()):
            self.prompt(HINTS[part][0])
            return
        fault = framework.first_block(text, self.current_checks())
        if fault and part not in self.bounced and self.provider == "local":
            # The online reviewer applies the same checks itself. Locally, one precise
            # bounce per sub-step keeps the bar real without trapping the player.
            self.bounced.add(part)
            self.prompt(self.fault_message(fault), tag=self.fault_tag(fault))
            return
        result = self.coached(text, EXPLANATION_OBJECTIVES[part], HINTS[part][0])
        if result and result["verdict"] != "advance":
            self.prompt(result["reply"], tag=self.result_tag(result))
            return
        if not result:
            self.needs_selfcheck = True
        self.answers[part] = text
        self.hint_count = 0
        label = next(l for k, _, l, _ in framework.MAIN_TRACK if k == part)
        passed = self.tag("pass", ("已收下 · " if result else "已记下 · ") + label)
        if part != "boundary":
            next_prompt = VARIATION_QUESTION if part == "mechanism" else BOUNDARY_QUESTION
            if self.difficulty > 0:
                next_prompt += "请说清哪项条件必须保持不变。"
            elif self.difficulty < 0:
                next_prompt = HINTS["example" if part == "mechanism" else "boundary"][0]
            self.prompt(self.followup(result, next_prompt), tag=passed)
        elif self.needs_selfcheck:
            check = (f"你留下的判断依据是「{self.answers['mechanism']}」。\n"
                     f"词卡上的正例写着「{self.row['example']}」\n再看边界「{self.row['boundary']}」\n"
                     "只凭你的依据，能说清这两例为什么该分开，或差别有多大吗？核对后可以命名，也可以修改解释。")
            self.prompt(self.followup(result, check), tag=self.tag("pass", "三步齐了 · 请对照自查"))
        else:
            self.enter_naming(result)

    def result_tag(self, result):
        issue = framework.ISSUES.get(result.get("issue", ""), "")
        if result["verdict"] == "neutral":
            return self.tag("note", "导师答疑")
        return self.tag("gap", "待补 · " + (issue or "再推敲一处"))

    @staticmethod
    def followup(result, next_prompt):
        if not result:
            return next_prompt
        note = result["reply"]
        if note == next_prompt or "？" in note or "?" in note:
            return next_prompt
        return note + "\n" + next_prompt

    def enter_naming(self, result=None):
        self.change_stage("name")
        if len(self.answers) < len(SUBSTEPS):
            self.prompt("从你已有的线索里选一个落脚点，再把关键区别压进一个短名字。你想叫什么？")
            return
        self.retelling = (f"我是{self.visual()['residentName']}。你交给我的说法是「{self.answers['mechanism']}」。"
                          f"要用它认事情，你给的例子是「{self.answers['example']}」。"
                          f"到「{self.answers['boundary']}」这条界线，我得重新判断。"
                          f"下次遇见像「{self.row['scene']}」的场面，我会先按你的依据判断，再动一处条件复查。")
        question = (self.retelling + "\n你先把对象连成了一条判断依据，再用一个仍成立的例子和一个近邻检验了它。"
                    "现在把你想留下的区别压进一个短名字，你想叫什么？")
        self.prompt(self.followup(result, question), tag=self.tag("pass", "居民复述 · 进入命名"))

    def naming(self, text):
        if not self.name:
            candidate = re.sub(r"^(?:我想把它叫作|我想叫它|我给它起名叫|我给它起名为|我把它叫作|我把它叫做|我叫它|我取名为|我想叫)", "", text.strip()).strip("《》「」“”‘’ \"。！")
            if (not normalized(candidate) or not all(c.isalnum() or c in "·-" for c in candidate)
                    or len(candidate) > 18 or mentions_label(candidate, self.row)
                    or normalized(candidate) in {"不知道", "我不知道", "不会", "帮我起名", "不知道叫什么"}):
                self.prompt("留一个你自己造的短名，避开原词。你打算用哪几个字承接刚才的解释？")
                return
            self.name = candidate
            self.prompt(f"我把「{self.name}」念了一遍。你用了哪个字交代它属于哪一类，又用哪个字留下关键区别？",
                        tag=self.tag("pass", "已登记新名"))
            return
        if not substantive(text) or normalized(text) == normalized(self.name):
            self.prompt(f"从「{self.name}」里挑一个字，说说少了它容易把什么东西也算进来。")
            return
        question = f"为「{self.name}」找个这局没谈过的情形。你会怎样用刚才的依据判断它算不算，或算到什么程度？"
        result = self.coached(text, f"检查玩家已造的名字「{self.name}」和理由有没有收住刚才检验过的区别。只审名，保留玩家的命名权。",
                              "你留下的哪个字，能帮我分清刚才那对例子？")
        if result and result["verdict"] != "advance":
            self.prompt(result["reply"], tag=self.result_tag(result))
            return
        self.rationale = text
        self.change_stage("reflect")
        if "before" in self.calibration:
            question += f" 开讲前你的把握是 {self.calibration['before']}，现在也可报「把握 1」到「把握 5」。"
        self.prompt(self.followup(result, question), tag=self.tag("pass", "命名完成 · 进入回望"))

    def reflect(self, text):
        if not substantive(text):
            self.prompt(HINTS["reflect"][1 if self.reflections else 0])
            return
        if self.reflections:
            objective = "检验玩家说出的哪一种观察会让原判断失效、变得没把握，或需要缩小范围。"
        else:
            objective = "检验迁移。玩家在新情形里作了什么判断或预测，用到先前哪条关系？若只重述定义，问在这件事里会看到什么。"
        result = self.coached(text, objective, HINTS["reflect"][1 if self.reflections else 0])
        if result and result["verdict"] != "advance":
            self.prompt(result["reply"], tag=self.result_tag(result))
            return
        self.reflections.append(text)
        if len(self.reflections) == 1:
            self.prompt(self.followup(result, "在这个新情形里，哪条容易忽略的线索会让你改口或给规则加个限定？"),
                        tag=self.tag("pass", "已收下 · 迁移"))
        else:
            self.finish(result)

    def finish(self, result=None):
        complete = bool(self.rationale and self.reflections and len(self.answers) == len(SUBSTEPS))
        evaluation = "本局随记"
        if complete:
            if self.checked:
                evaluation = "学习者自查"
            elif self.provider == "local" or self.used_fallback or self.needs_selfcheck:
                evaluation = "含本地练习，待自查"
            else:
                evaluation = "在线导师复核"
        self.change_stage("done")
        self.card = {
            "term": self.row["term"], "name": self.name, "definition": self.row["definition"],
            "explanation": self.answers.get("mechanism", ""),
            "reflection": "\n".join(self.reflections), "example": self.answers.get("example", ""),
            "boundary": self.answers.get("boundary", ""), "rationale": self.rationale, "retelling": self.retelling,
            "evaluation": evaluation, "partial": not complete, "testPrediction": self.seal,
            "transfer": self.reflections[0] if self.reflections else "",
            "insight": self.reflections[1] if len(self.reflections) > 1 else "",
            "calibration": dict(self.calibration), "prediction": self.prediction,
            "takeaway": "下次碰到看似相同的情形，先只换一处细节，再看看你这次找出的依据是否还管用。",
        }
        self.prompt(self.followup(result, f"「{self.name}」和你的解释已记在卡里。" if self.name else "已收下这局实际留下的记录。"))

    def command(self, text):
        if text == "口令":
            self.prompt(protocol_play.COMMANDS)
        elif text in ("收", "收卡"):
            self.finish()
        elif text in ("出戏", "入戏"):
            self.in_character = text == "入戏"
            speaker = self.visual()["residentName"] if self.in_character and self.stage != "guess" else "主持人"
            self.prompt(f"{speaker}接话。{self.current_question()}")
        elif text == "快一点":
            self.brief = True
            self.prompt(self.current_question())
        elif text in ("难一点", "简单点"):
            self.difficulty = 1 if text == "难一点" else -1
            if self.stage == "guess" and self.difficulty < 0:
                self.next_clue()
            else:
                self.prompt(self.current_question())
        elif text == "换族":
            if self.stage == "guess":
                self.prompt("猜词时仍守着谜底。揭晓后可以换一族重讲。")
            else:
                self.family_index = 0 if self.family_index is None else (self.family_index + 1) % len(protocol_play.ISLANDS)
                self.answers.clear()
                self.reflections.clear()
                self.calibration.clear()
                self.name = self.rationale = self.retelling = ""
                self.checked = self.needs_selfcheck = False
                self.bounced.clear()
                self.seal = ""
                self.waiting_for_seal = False
                self.enter_explanation("换一座岛，重新讲")
        elif text in ("跳到命名", "跳到回望"):
            self.waiting_for_seal = False
            if self.stage == "guess":
                self.prompt(f"这次要讲的是「{self.row['term']}」。")
            if text == "跳到命名":
                self.change_stage("name")
                self.name = self.rationale = ""
                self.reflections.clear()
                self.enter_naming()
            else:
                self.change_stage("reflect")
                self.prompt(self.current_question())
        elif text.startswith("封存") and self.stage == "guess":
            guess = text[2:].strip(" ：:")
            if guess:
                self.prediction = guess
                self.prompt("预测已封存，揭晓时一起回看。")
            else:
                self.prompt("在「封存」后写下你的预测。")
        elif re.fullmatch(r"把握\s*[1-5１-５]", text):
            when = "before" if self.stage == "explain" and not self.answers else "after" if self.stage == "reflect" else ""
            if when:
                self.calibration[when] = int(text[-1])
                self.prompt("记下了。" + self.current_question())
            else:
                self.prompt("在刚开始解释或进入回望时，可以报一次把握。")
        else:
            return False
        return True

    def current_question(self):
        if self.stage == "guess":
            return ("哪一处细节能把最像的两个候选分开？" if self.difficulty > 0
                    else "按已经翻开的线索，你想猜哪个词？")
        if self.stage == "explain":
            if len(self.answers) == len(SUBSTEPS):
                return "对照词卡的正例和边界，你要修改还是自查完成？"
            if not self.answers:
                return self.relation_question()
            return HINTS[SUBSTEPS[len(self.answers)]][2 if self.difficulty < 0 else 0]
        if self.stage == "name":
            if self.name:
                return f"「{self.name}」的哪个字把容易混进来的近邻挡住了？"
            return HINTS["name"][2 if self.difficulty > 0 else 0] + " 你想叫什么？"
        return HINTS["reflect"][1 if self.reflections or self.difficulty > 0 else 0]

    def submit(self, data):
        text, action = turn_input(data, self.revision, self.stage)
        actions = self.actions()
        if text:
            shortcut = {"提示": "hint", "再来一条": "hint", "认输": "reveal",
                        "揭晓": "reveal", "自查完成": "selfcheck", "收卡": "finish"}.get(text)
            if shortcut in actions:
                action = shortcut
        if action and action not in actions:
            raise GameError("此幕无法执行这个动作。", 409)
        self.say("user", text or actions[action])
        if self.provider != "local":
            self.notice = ""
        if text and not action and self.command(text):
            pass
        elif action:
            self.do_action(action)
        elif self.waiting_for_seal:
            if substantive(text):
                self.seal = text
                self.waiting_for_seal = False
                self.prompt("预测已写下。可以动手比较或对照刚才的两例，看看是否要修改。\n" + self.current_question())
            else:
                self.prompt("先选一处改动，再说你预计会看到的结果。")
        elif self.stage == "guess":
            if is_guess(text, self.row):
                self.enter_explanation("猜中了，就是")
            else:
                remaining = self.clues[min(self.clues_given, len(self.clues) - 1)]
                result = self.coached(
                    text,
                    "只在玩家明确猜中同一义项或等义称呼时通过。若只描述一个特征、近邻或要求公布答案，守密并围绕差异给一条线索。",
                    remaining,
                )
                if result and result["verdict"] == "advance":
                    self.enter_explanation("你说的是同一个概念，它在词卡上记作")
                elif result:
                    self.prompt(result["reply"], tag=self.tag("note", "还没猜中"))
                else:
                    self.next_clue(guessed=True)
        elif self.stage == "explain":
            self.explain(text)
        elif self.stage == "name":
            self.naming(text)
        else:
            self.reflect(text)
        self.revision += 1


class GameStore:
    def __init__(self, data_dir):
        if __package__:
            from . import workshop
        else:
            import workshop
        self.workshop = workshop
        self.rows = {}
        self.index = {}
        self.summaries = []
        self.sessions = {}
        self.lock = threading.Lock()
        for category in REGIONS:
            path = Path(data_dir) / (category + ".json")
            if not path.exists():
                continue
            rows = json.loads(path.read_text(encoding="utf-8"))
            self.rows[category] = rows
            for row in rows:
                if row["id"] in self.index:
                    raise ValueError("Duplicate concept ID: " + row["id"])
                row["category"] = category
                self.index[row["id"]] = row
                public = {key: row[key] for key in ("id", "term", "category", "scope", "scene")}
                public["visual"] = illustration(category, row, revealed=True)
                self.summaries.append(public)

    def catalog(self):
        items = []
        for category, rows in self.rows.items():
            scopes = list(dict.fromkeys(r["scope"] for r in rows))
            items.append({"id": category, "name": REGIONS[category][0], "count": len(rows), "scopes": scopes})
        return {"categories": items, "concepts": self.summaries, "providers": providers.list_providers(),
                "modes": self.workshop.catalog(),
                "teachers": [{"id": key, "name": name} for key, name in TEACHERS.items()]}

    def create(self, data):
        if set(data) - {"category", "scope", "teacher", "provider", "conceptId", "mode"}:
            raise GameError("开局请求中含有无法识别的字段。")
        category = input_string(data, "category", "general")
        scope = input_string(data, "scope", "全部")
        teacher = input_string(data, "teacher", "guide")
        provider = input_string(data, "provider", "local")
        known = input_string(data, "conceptId")
        mode = input_string(data, "mode")
        if category not in self.rows or teacher not in TEACHERS:
            raise GameError("请选择词库中的领域和导师。")
        configured = {p["id"] for p in providers.list_providers() if p["configured"]}
        if provider not in configured:
            raise GameError("所选模型尚未配置，请选择可用的导师服务。")
        choices = [r for r in self.rows[category] if scope == "全部" or r["scope"] == scope]
        if not choices:
            raise GameError("所选范围内没有词条。")
        if mode and mode not in self.workshop.MODES:
            raise GameError("请选择玩法册中的练习。")
        if known:
            row = self.index.get(known)
            if not row or category != row["category"] or scope not in ("全部", row["scope"]):
                raise GameError("这个词条不属于所选领域或范围。")
        else:
            row = secrets.choice(choices)
        if mode:
            game = self.workshop.WorkshopRound(mode, row, choices, scope, teacher, provider)
        else:
            game = Round(row, category, scope, teacher, provider)
        game.start(known)
        with self.lock:
            now = time.monotonic()
            for old_id in [sid for sid, r in self.sessions.items() if now - r.last_active > SESSION_TTL]:
                del self.sessions[old_id]
            if len(self.sessions) >= SESSION_LIMIT:
                raise GameError("当前同时进行的航行较多，请稍后再试。", 503)
            self.sessions[game.id] = game
        return game.public()

    def find(self, session_id):
        with self.lock:
            game = self.sessions.get(session_id)
            now = time.monotonic()
            if game is None or now - game.last_active > SESSION_TTL:
                self.sessions.pop(session_id, None)
                raise GameError("这次航行已结束或已过期，可以重新开局。", 404)
            game.last_active = now
            return game

    def get(self, session_id):
        game = self.find(session_id)
        with game.lock:
            return game.public()

    def turn(self, session_id, data):
        game = self.find(session_id)
        with game.lock:
            game.submit(data)
            return game.public()
