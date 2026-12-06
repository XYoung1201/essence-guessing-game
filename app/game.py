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
    from . import providers
    from .scenery import illustration
else:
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
    "guide": "我只会用平常的话。你能讲讲眼前这件事，好让我下次认出来吗？",
    "scholar": "近邻常常长得很像。我要把两件事分开，该认准什么条件？",
    "maker": "我想照着你的话试一遍。你会让我先留意什么，接着看什么？",
}
HINTS = {
    "explain": (
        "先替我圈出眼前的一件事。要把这件事认出来，你最不能漏掉哪一步？",
        "把人或物放回你的说法里。谁做了什么，或哪些东西之间有怎样的关系？",
        "试着只改一处条件。前后两种情形，还应该归到同一类吗？",
    ),
    "name": (
        "先定落脚点。你要起名的是一件东西、一个动作，还是一种关系？",
        "从解释里只留一个区分近邻的特点，把它和刚才的落脚点拼起来。",
        "读一遍你手里的几个字。陌生人凭字面会把哪一种近邻也算进来？",
    ),
    "reflect": (
        "想想你最初的猜测。后来哪处细节让你改了主意？",
        "换掉外表、地点或人物之中的一项，你的判断会怎样变？",
    ),
}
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
    return (len(compact) >= 3 and len(set(compact)) >= 2
            and compact not in {"不知道", "我不知道", "不清楚", "不知道啊", "想不出来",
                                "随便写写", "跳过吧", "我不会", "给我答案", "无所谓"})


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
    last_active: float = field(default_factory=time.monotonic)
    lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def say(self, role, text):
        self.turns.append({"role": role, "text": text})

    def prompt(self, text):
        self.say("teacher", text)

    def change_stage(self, stage):
        self.stage = stage
        self.hint_count = 0

    def visual(self):
        if self.stage == "guess":
            # Catalogue entries are searchable. A unique scene title or variation
            # would identify the private card even without an explicit concept ID.
            return illustration(self.category, {"scene": REGIONS[self.category][1]}, revealed=False)
        return illustration(self.category, self.row, revealed=True)

    def actions(self):
        if self.stage == "guess":
            return {"hint": "再给一条线索", "reveal": "揭晓谜底"}
        if self.stage == "explain":
            if len(self.answers) == len(SUBSTEPS):
                return {"selfcheck": "已对照，自查完成", "revise": "我想修改解释"}
            return {"hint": "给我一点提示"}
        if self.stage == "name":
            result = {"hint": "给我命名提示"}
            if self.name:
                result["revise"] = "重新起名"
            return result
        if self.stage == "reflect":
            result = {"hint": "给我一点提示"}
            if self.reflections:
                result["finish"] = "收下本质卡"
            return result
        return {}

    def public(self):
        revealed = self.stage != "guess"
        return {
            "id": self.id, "revision": self.revision, "stage": self.stage,
            "teacher": self.teacher, "category": self.category, "scope": self.row["scope"] if revealed else self.scope,
            "provider": self.provider, "scene": self.row["scene"] if revealed else REGIONS[self.category][1],
            "visual": self.visual(), "turns": list(self.turns),
            "actions": [{"id": key, "label": val} for key, val in self.actions().items()],
            "concept": {k: self.row[k] for k in PUBLIC_CONCEPT} if revealed else None,
            "card": self.card, "notice": self.notice,
        }

    def start(self, known):
        if self.provider == "local":
            self.notice = LOCAL_NOTICE
        if known:
            self.enter_explanation("你选择了")
            return
        self.clues = self.build_clues()
        opening = OPENINGS[self.teacher]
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
        else:
            line = "这几条线索都已翻开。你想再猜一次，还是揭晓？"
            if mentions_label(line, self.row):
                line = self.clues[-1]
        self.prompt(line)

    def enter_explanation(self, intro):
        self.change_stage("explain")
        row = self.row
        name = self.visual()["residentName"]
        self.prompt(f"{intro}「{row['term']}」。现在从岛民的语言里拿走这个词，眼前的事照常发生。\n"
                    f"{row['scene']}。{name}翻开空白的记录簿，想给下一个来到这里的人留张字条。\n"
                    f"“{EXPLANATION_PROMPTS[self.teacher]}”")

    def coached(self, text, objective, fallback):
        if self.provider == "local":
            return None
        context = {"stage": self.stage, "teacher": self.teacher, "concept": self.row,
                   "history": list(self.turns)[:-1], "answer": text,
                   "objective": objective, "reference_reply": fallback}
        try:
            return providers.coach(self.provider, context)
        except providers.ProviderError:
            self.notice = FALLBACK_NOTICE
            return None

    def do_action(self, action):
        if action == "reveal":
            self.enter_explanation("谜底揭晓。刚才的线索指向")
        elif action == "hint":
            if self.stage == "guess":
                self.next_clue()
            else:
                hints = HINTS[self.stage]
                self.prompt(hints[min(self.hint_count, len(hints) - 1)])
                self.hint_count += 1
        elif action == "selfcheck":
            self.enter_naming()
        elif action == "revise":
            if self.stage == "name":
                self.name = ""
                self.prompt("把刚才那个名字暂且搁下。你现在想留下哪几个字？")
            else:
                self.answers.clear()
                self.needs_selfcheck = False
                self.hint_count = 0
                self.prompt("我的纸上又空出了一行。请用自己的话重新解释一遍。")
        elif action == "finish":
            self.finish()

    def explain(self, text):
        if len(self.answers) == len(SUBSTEPS):
            self.prompt("对照刚才的两种情形，再看自己的解释。需要调整就点「我想修改解释」，核对完可以继续命名。")
            return
        part = SUBSTEPS[len(self.answers)]
        if part == "mechanism" and mentions_label(text, self.row):
            self.prompt("你刚用了岛上失去的那个词。遮住它和它的近义词，能从眼前发生的事重新讲一次吗？")
            return
        if not substantive(text) or normalized(text) in {normalized(x) for x in self.answers.values()}:
            self.prompt({"mechanism": "请从你眼前的一处变化或关系说起，我该怎样认出它？",
                         "example": "换成一件真的能遇到的事，指出哪一处合乎你刚才的说法。",
                         "boundary": "试着改动上一例里的一项条件。到哪一步你会改判？"}[part])
            return
        objectives = {
            "mechanism": "本轮只审玩家能否用岛民可用的语言，交代可理解的机制或判别关系。正例和边界各在后续回合检验。",
            "example": "本轮只审玩家的正例是否贴合本义和先前的解释，指出哪一个具体条件吻合。边界将在下一轮考查。",
            "boundary": "本轮只审这一近似反例和理由能否区分边界；结合玩家此前自己的解释和正例，检查是否有实质错误。",
        }
        next_prompt = {
            "mechanism": "我先记下你的说法。给我举一件具体的事，指出它哪里合乎你刚才说的条件？",
            "example": "现在把条件轻轻改动一下。什么情形看着相像，你却会把它排除在外？请说说分界在哪里。",
            "boundary": "把这条分界和前面的解释放在一起看看。",
        }[part]
        result = self.coached(text, objectives[part], next_prompt)
        if result and result["verdict"] != "advance":
            self.prompt(result["reply"])
            return
        if not result:
            self.needs_selfcheck = True
        self.answers[part] = text
        self.hint_count = 0
        if part != "boundary":
            self.prompt(self.followup(result, next_prompt))
        elif self.needs_selfcheck:
            self.prompt(f"词卡上的正例写着：{self.row['example']}\n再看边界：{self.row['boundary']}\n"
                        "请核对自己写的解释：它能容纳正例、排除近邻，并说清理由吗？核对完可进入命名，也能回头修改。")
        else:
            self.enter_naming()

    @staticmethod
    def followup(result, next_prompt):
        if not result or result["reply"] == next_prompt:
            return next_prompt
        return result["reply"] + "\n" + next_prompt

    def enter_naming(self):
        self.change_stage("name")
        self.retelling = (f"我是{self.visual()['residentName']}。你交给我的说法是「{self.answers['mechanism']}」。"
                          f"要用它认事情，你给的例子是「{self.answers['example']}」。"
                          f"到「{self.answers['boundary']}」这条界线，我得重新判断。")
        self.prompt(self.retelling + "\n从刚才的解释里，选一类事物，再选一个区别于近邻的特征。"
                    "把这两点压进一个你自己造的短名字，你想叫它什么？")

    def naming(self, text):
        if not self.name:
            candidate = re.sub(r"^(?:我想把它叫作|我想叫它|我给它起名叫|我给它起名为|我把它叫作|我把它叫做|我叫它|我取名为|我想叫)", "", text.strip()).strip("《》「」“”‘’ \"。！")
            if (not normalized(candidate) or not all(c.isalnum() or c in "·-" for c in candidate)
                    or len(candidate) > 18 or mentions_label(candidate, self.row)
                    or normalized(candidate) in {"不知道", "我不知道", "不会", "帮我起名", "不知道叫什么"}):
                self.prompt("留一个你自己造的短名，避开原词。你打算用哪几个字承接刚才的解释？")
                return
            self.name = candidate
            self.prompt(f"我把「{self.name}」念了一遍。你用了哪个字交代它属于哪一类，又用哪个字留下关键区别？")
            return
        if not substantive(text) or normalized(text) == normalized(self.name):
            self.prompt(f"从「{self.name}」里挑一个字，说说少了它容易把什么东西也算进来。")
            return
        question = f"如果换一个人物、地点或外形，什么条件还必须保留，你才肯沿用「{self.name}」？"
        result = self.coached(text, f"检查玩家已造的名字「{self.name}」和本次命名理由；只审名，不给候选名。", question)
        if result and result["verdict"] != "advance":
            self.prompt(result["reply"])
            return
        self.rationale = text
        self.change_stage("reflect")
        self.prompt(self.followup(result, question))

    def reflect(self, text):
        if not substantive(text):
            self.prompt("挑一个你会改的条件，说说改了之后你会怎样判断。")
            return
        question = "把这条分界带回生活。下次碰到什么事，你会用它重新做一次判断？"
        result = self.coached(text, "围绕玩家这次的回望，点明一处具体的条件、界限或迁移；只评当前回答。", question)
        if result and result["verdict"] != "advance":
            self.prompt(result["reply"])
            return
        self.reflections.append(text)
        if len(self.reflections) == 1:
            self.prompt(self.followup(result, question))
        else:
            self.finish()

    def finish(self):
        self.change_stage("done")
        self.card = {
            "term": self.row["term"], "name": self.name, "definition": self.row["definition"],
            "explanation": self.answers["mechanism"],
            "reflection": "\n".join(self.reflections), "example": self.answers["example"],
            "boundary": self.answers["boundary"], "rationale": self.rationale, "retelling": self.retelling,
            "evaluation": "学习者自查" if self.needs_selfcheck else "在线导师复核",
        }
        self.prompt(f"{self.visual()['residentName']}把「{self.name}」和你写的解释记在了一起。"
                    "下次在别处碰见一个仅差一项条件的近邻，试着用自己的新名辨认它。")

    def submit(self, data):
        if set(data) - {"text", "action", "revision"}:
            raise GameError("回合请求中含有无法识别的字段。")
        if "revision" in data:
            version = data["revision"]
            if type(version) is not int or version < 0:
                raise GameError("回合版本有误。")
            if version != self.revision:
                raise GameError("这一局已有新的回复，请重新打开当前对话。", 409)
        if self.stage == "done":
            raise GameError("本局已经收卡。", 409)
        text = input_string(data, "text", limit=MAX_TEXT)
        action = input_string(data, "action", limit=30)
        if bool(text) == bool(action):
            raise GameError("请提交一句话，或选一个当前动作。")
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
        if action:
            self.do_action(action)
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
                    self.prompt(result["reply"])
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
                "teachers": [{"id": key, "name": name} for key, name in TEACHERS.items()]}

    def create(self, data):
        if set(data) - {"category", "scope", "teacher", "provider", "conceptId"}:
            raise GameError("开局请求中含有无法识别的字段。")
        category = input_string(data, "category", "general")
        scope = input_string(data, "scope", "全部")
        teacher = input_string(data, "teacher", "guide")
        provider = input_string(data, "provider", "local")
        known = input_string(data, "conceptId")
        if category not in self.rows or teacher not in TEACHERS:
            raise GameError("请选择词库中的领域和导师。")
        configured = {p["id"] for p in providers.list_providers() if p["configured"]}
        if provider not in configured:
            raise GameError("所选模型尚未配置，请选择可用的导师服务。")
        if known:
            row = self.index.get(known)
            if not row or category != row["category"] or scope not in ("全部", row["scope"]):
                raise GameError("这个词条不属于所选领域或范围。")
        else:
            choices = [r for r in self.rows[category] if scope == "全部" or r["scope"] == scope]
            if not choices:
                raise GameError("所选范围内没有词条。")
            row = secrets.choice(choices)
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
