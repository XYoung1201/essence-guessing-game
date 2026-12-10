"""The training framework shared by the engine, the online tutor and the page.

Every exercise answers three questions, and this module keeps them in one place:
what the round trains (muscle), what makes it worth playing (hook), and what
the player has to produce before the round counts as real practice (evidence).
It also holds the wording rules for the host and residents, the precision
checks applied to a player's answer, and the names of the faults a reviewer
may point out.
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# Fault names. A reviewer names at most one per turn, in the player's terms.
# ---------------------------------------------------------------------------
ISSUES = {
    "circular": "循环",
    "blackbox": "黑盒词",
    "too_wide": "太宽",
    "too_narrow": "太窄",
    "missing_role": "漏角色",
    "foreign_word": "越界词",
    "no_link": "缺联系",
    "two_changes": "一次动了两处",
    "unsupported": "缺理由",
    "none": "",
}

# Words that sound like an explanation while hiding the working parts.
VAGUE_WORDS = ("某种", "之类", "等等", "差不多", "反正", "大概", "就是那种", "什么的",
               "一种感觉", "说不清", "本质上", "各种", "一些东西", "某些")
# Signs that the player connected two things rather than listing them.
LINK_MARKERS = ("因为", "所以", "如果", "只要", "只有", "就会", "就能", "就要", "才", "越", "使", "让", "导致",
                "取决", "决定", "之间", "随着", "对应", "跟着", "一旦", "于是", "从而", "以便",
                "通过", "当", "则", "比", "相等", "等于", "超过", "低于")
# Signs that the player said why a judgement holds.
REASON_MARKERS = ("因为", "由于", "所以", "在于", "凭", "靠", "依然", "仍", "还是", "照样",
                  "一样", "也", "因此", "可见", "说明")
# Signs that a boundary case changes something specific.
CHANGE_MARKERS = ("改", "换", "变", "去掉", "拿掉", "没有", "少了", "多了", "如果", "要是",
                  "假如", "一旦", "只动", "不再", "移开", "换成")
# Signs that the player committed to a verdict on the changed case.
VERDICT_MARKERS = ("不算", "不再", "不是", "改判", "拿不准", "不一定", "不能", "就算", "仍算",
                   "失效", "不会", "算", "不成立", "说不准", "要看")
MATH_SIGNS = re.compile(r"[=≠<>≤≥±∝∈∉⊂⊆∥⊥·×÷√∑∫→]")

# ---------------------------------------------------------------------------
# The four acts. Each sub-step of the main line names its goal and checks.
# kind "need": the answer should show this; "avoid": the answer should not.
# "block" marks the checks the local tutor enforces once before moving on.
# ---------------------------------------------------------------------------
MAIN_TRACK = (
    ("mechanism", "解释", "拆解", "指出起作用的对象，说清它们怎样联系"),
    ("example", "解释", "正例", "换掉一处表面细节，说明为什么仍然算"),
    ("boundary", "解释", "边界", "只改一处，说出判断怎样翻转或变得拿不准"),
    ("seal", "解释", "预测", "照自己的规则，先预测一次改变的结果"),
    ("name", "命名", "新名", "属加种差，压成一个自己造的短名"),
    ("rationale", "命名", "命名理由", "说清哪个字交代类别，哪个字挡住近邻"),
    ("transfer", "回望", "迁移", "在一个没见过的情形里用同一条关系作判断"),
    ("insight", "回望", "改口条件", "说出什么观察会让你改判或缩小范围"),
)

RUBRICS = {
    "mechanism": (
        {"id": "link", "kind": "need", "label": "说出联系", "any": LINK_MARKERS + ("关系",),
         "math": True, "block": False,
         "tip": "用「当……时」「只要……就」这样的话把两样东西连起来。"},
        {"id": "objects", "kind": "need", "label": "点名眼前的对象", "any": (), "block": False,
         "tip": "从场景里挑出起作用的人、物或量。"},
        {"id": "vague", "kind": "avoid", "label": "不用含糊词", "any": VAGUE_WORDS, "block": True,
         "issue": "blackbox", "tip": "把「{word}」换成岛民能亲眼看到的一件事。"},
        {"id": "lost", "kind": "avoid", "label": "不用失去的词", "any": (), "block": True,
         "issue": "circular", "tip": "遮住失去的词，从眼前发生的事重讲。"},
    ),
    "example": (
        {"id": "reason", "kind": "need", "label": "说出凭什么仍算", "any": REASON_MARKERS + LINK_MARKERS,
         "math": True, "block": False, "tip": "补一句「我仍这样判，因为……」。"},
        {"id": "vague", "kind": "avoid", "label": "不用含糊词", "any": VAGUE_WORDS, "block": True,
         "issue": "blackbox", "tip": "把「{word}」换成一个具体的细节。"},
    ),
    "boundary": (
        {"id": "change", "kind": "need", "label": "指明改动哪一处", "any": CHANGE_MARKERS,
         "math": True, "block": True, "issue": "two_changes",
         "tip": "先说「只把……换成……」，其余照旧。"},
        {"id": "verdict", "kind": "need", "label": "给出改判或拿不准", "any": VERDICT_MARKERS,
         "math": True, "block": False, "tip": "说清改动后还算不算，或者为什么拿不准。"},
        {"id": "vague", "kind": "avoid", "label": "不用含糊词", "any": VAGUE_WORDS, "block": True,
         "issue": "blackbox", "tip": "把「{word}」换成一处可以观察的差别。"},
    ),
    "name": (
        {"id": "short", "kind": "limit", "label": "短名", "limit": 8, "block": False,
         "tip": "名字越短，越要选准留下的字。"},
        {"id": "lost", "kind": "avoid", "label": "避开原词", "any": (), "block": True,
         "issue": "circular", "tip": "名字里不能带原词。"},
    ),
    "rationale": (
        {"id": "reason", "kind": "need", "label": "逐字交代用意", "any": ("字", "指", "表示", "说明", "代表", "留"),
         "block": False, "tip": "分别说哪个字交代类别，哪个字挡住近邻。"},
    ),
    "reflect": (
        {"id": "case", "kind": "need", "label": "落到一个新情形", "any": ("比如", "例如", "如果", "在", "当", "像"),
         "block": False, "tip": "先说一个这局没出现的具体情形。"},
        {"id": "reason", "kind": "need", "label": "说出用到的关系", "any": REASON_MARKERS + LINK_MARKERS,
         "math": True, "block": False, "tip": "说出你在那里看哪一处来判断。"},
        {"id": "vague", "kind": "avoid", "label": "不用含糊词", "any": VAGUE_WORDS, "block": False,
         "issue": "blackbox", "tip": "把「{word}」换成看得见的情形。"},
    ),
    "practice": (
        {"id": "vague", "kind": "avoid", "label": "不用含糊词", "any": VAGUE_WORDS, "block": True,
         "issue": "blackbox", "tip": "把「{word}」换成一个具体的细节。"},
    ),
}
PRACTICE_REASON = {"id": "reason", "kind": "need", "label": "附上理由", "any": REASON_MARKERS + LINK_MARKERS,
                   "math": True, "block": False, "tip": "题面要一句理由，补上「因为……」。"}

# Acceptance standard shared by every review, online or local.
STANDARD = ("评审标准：只按当前这一步的目标判。四条判准都满足才 advance："
            "一、只用居民或题面允许的说法，不借失去的词；二、不循环，不靠同义词互相解释；"
            "三、外延对，既不把近邻收进来，也不把真成员挡出去；四、讲出可在脑中走一遍的联系、角色或约定。"
            "不满足时，从「循环、黑盒词、太宽、太窄、漏角色、越界词、缺联系、一次动了两处、缺理由」里只挑最要紧的一项，"
            "填进 issue；通过或只是给提示时 issue 填 none。")

SPEECH_RULES = ("话术规范：一、一回合只做一件事。advance 时用一句话复述玩家已经说清的具体区别；"
                "retry 时先用「」引出玩家原话里的一个词或短语，再只问一个他能亲手检验的问题，整段至多一个问号。"
                "二、不空夸，不写「太棒了」「非常好」「完美」这类评价，承认进展时说出具体是哪一处。"
                "三、不讲课，不提理论名、人名、研究，也不写范本定义或替玩家下结论。"
                "四、入戏时只用居民的原初词，用他的口癖和处境表现困惑，不用他没有的概念。"
                "五、全程中文，不夹英文单词或括号注释，公式与单位符号照用。"
                "六、reply 不超过一百二十个字，不分点，不用标题、加粗或列表。")

PRAISE = ("太棒了", "非常好", "完美", "真棒", "好极了", "很棒", "厉害", "了不起", "精彩")
MAX_REPLY = 260

# ---------------------------------------------------------------------------
# Muscle, hook and evidence for each act and each authored exercise.
# ---------------------------------------------------------------------------
ACT_FRAMES = {
    "guess": {"muscle": "从本质线索逆推概念", "hook": "线索由核向外逐层翻开，悬念一步步收紧",
              "evidence": "猜中同一义项，或揭晓后回看哪一条线索已锁定它"},
    "explain": {"muscle": "把直觉拆成可复现的联系", "hook": "岛民缺这个词，此刻又真的需要它",
                "evidence": "拆解、正例、边界三步都由你亲口说出"},
    "name": {"muscle": "把解释压回一个词", "hook": "你造的词会登录进这座岛的词典",
             "evidence": "一个自己造的短名，加一句逐字理由"},
    "reflect": {"muscle": "把这局的关系带到新情形", "hook": "回看自己的把握怎样变化",
                "evidence": "一次迁移判断，加一个会让你改口的观察"},
}

MODE_FRAMES = {
    "boundary-sprint": ("外延精度", "八张现场记录，一张比一张刁钻", "一句能回放全部记录的判据，改判要注明"),
    "definition-audit": ("审辨定义", "三份稿里只有一份能贴出来", "每份稿各给一个病名和一个裁错的例子"),
    "word-neighbors": ("近义词的分界", "雨洗过的信，每个空只能二选一", "一条能同时解释两封信的用词分界"),
    "inside-outside": ("从实例归纳", "只看牌不看词，猜门牌上写什么", "一条能过全部牌的规矩"),
    "stance-alchemy": ("识破修辞立场", "同一件事写褒贬两版，再请对手认领", "指出每版偷渡的结论和中立的代价"),
    "compression-ladder": ("取舍与压缩", "四十字、二十字、八字，一级级砍", "每级都说清砍掉什么、保住什么"),
    "forge-metaphor": ("生动而不失真", "给孩子造一个比方", "一张映射表和比方失效的边界"),
    "prototype-ladder": ("分开像和算", "直觉榜和定义榜并排对照", "说清两把尺各量什么"),
    "frame-repair": ("清点必需角色", "一个个拿掉角色，看事情怎样变质", "拣出缺了就不成立的承重角色"),
    "metaphor-archaeology": ("看见日常比方", "从口头禅里挖出一整套暗中的推论", "一个比方带进来的推论和换说法后的差别"),
    "structure-hunter": ("跨领域迁移", "在三个远领域找同一副骨架", "一条对得上的关系和一条对不上的关系"),
    "meaning-drift": ("追踪词义变化", "从旧纸片推出词义走过的路", "一类变化和一座能走通的桥"),
    "foreign_treasure": ("为无名经验造词", "三幅异乡生活景，最后揭开真词", "一个自铸的词和与真词的逐处对照"),
    "fill_word": ("给日常经验补词", "把说不出名的经验讲给新人", "一段可复现的机制和一个能用进句子的词"),
    "private_word": ("磨准自己的感受", "只跟着你描述的形状走", "一枚征兆、一个近邻差别和一个称呼"),
    "concept_chain": ("概念之间的咬合", "四张字据连成一张图", "后一条解释用上前一条的说法"),
    "no_core": ("诚实面对没有核心的词", "每下一次定义就被邻桌反例推翻", "一束相似线索和一条为目的立的桩"),
    "world_builder": ("站到出题人一边", "你删词，学生钻空子", "两轮堵漏和最要紧的一刀"),
    "two_worlds": ("找出必须保住的部分", "同一个词讲给两位缺不同词的居民", "两版解释逐行对照，圈出存活的核"),
    "concept_graft": ("组合出新概念", "两种旧材料合起来冒出新规矩", "一条只有合起来才出现的规则和新名"),
    "envoy": ("从用法反推词义", "外岛使节把一个词用歪了", "先说他对的一半，再教他校准"),
    "expedition": ("一组概念连讲", "三座岛一条航线，前站的词带到后站", "三个新名和一张概念关系图"),
    "reverse": ("站在出题人一边", "你出题，导师来猜", "线索由核向外，最后亲自铸名"),
    "primitive": ("用最朴素的小词解释", "母语只剩一小撮词", "解释触底的那一层和亲自铸的名"),
    "chain": ("递归拆难词", "解释里的每个难词都要接着拆", "走到地面后接回原词"),
    "specialty": ("同范畴连续辨认", "三格连排，并桌比较", "一种共用的辨别办法和新案检验"),
}


def mode_frame(key):
    muscle, hook, evidence = MODE_FRAMES[key]
    return {"muscle": muscle, "hook": hook, "evidence": evidence}


# ---------------------------------------------------------------------------
# Precision checks.
# ---------------------------------------------------------------------------
def _compact(text):
    return unicodedata.normalize("NFKC", text).casefold()


def found(text, words):
    folded = _compact(text)
    return next((w for w in words if w and _compact(w) in folded), "")


def meaningful_length(text):
    return sum(unicodedata.category(c)[0] in "LNMS" for c in text)


def checks_for(part, lost=(), objects=(), limit=None, asks_reason=False):
    """Return the public checks for one step, with lists filled for this card."""
    result = []
    for check in RUBRICS.get(part, ()):
        item = dict(check)
        if item["id"] == "lost":
            item["any"] = tuple(lost)
        if item["id"] == "objects":
            item["any"] = tuple(objects)
        if item["id"] in ("lost", "objects") and not item["any"]:
            continue
        result.append(item)
    if part == "practice" and asks_reason:
        result.insert(0, dict(PRACTICE_REASON))
    if limit:
        result.insert(0, {"id": "limit", "kind": "limit", "label": f"限 {limit} 字", "limit": limit,
                          "block": True, "tip": "保住最要紧的那条区别，其余砍掉。"})
    return result


def assess(text, checks):
    """Evaluate each check against an answer; the page runs the same logic live."""
    results = []
    length = meaningful_length(text)
    for check in checks:
        kind = check["kind"]
        if kind == "limit":
            ok, word = length <= check["limit"], ""
        else:
            word = found(text, check.get("any", ()))
            if kind == "need" and not word and check.get("math") and MATH_SIGNS.search(text):
                word = "符号"
            ok = bool(word) if kind == "need" else not word
        results.append({"id": check["id"], "label": check["label"], "ok": ok, "word": word,
                        "block": check.get("block", False), "issue": check.get("issue", ""),
                        "tip": check["tip"]})
    return results


def first_block(text, checks):
    """The single most important blocking fault in an answer, if any."""
    for result in assess(text, checks):
        if result["block"] and not result["ok"]:
            return result
    return None


def public_checks(checks):
    keys = ("id", "kind", "label", "any", "limit", "math", "tip")
    return [{k: list(v) if isinstance(v, tuple) else v for k, v in c.items() if k in keys} for c in checks]


def review_brief(checks):
    """Describe the step's checks for the online reviewer."""
    needs = [c["label"] for c in checks if c["kind"] == "need"]
    avoids = [c["label"] for c in checks if c["kind"] == "avoid"]
    parts = []
    if needs:
        parts.append("这一步要看到：" + "、".join(needs) + "。")
    if avoids:
        parts.append("这一步要避开：" + "、".join(avoids) + "。")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Wording rules for a tutor reply.
# ---------------------------------------------------------------------------
_LATIN_WORD = re.compile(r"[A-Za-z]{4,}")
_MARKDOWN = re.compile(r"\*\*|^\s*(?:#{1,6}\s|[-*]\s|\d+[.)]\s)", re.MULTILINE)


def reply_breaks_rules(reply, verdict, allowed_text=""):
    """Name the first wording rule a tutor reply breaks, or return an empty string."""
    if len(reply) > MAX_REPLY:
        return "too_long"
    if any(word in reply for word in PRAISE):
        return "praise"
    if _MARKDOWN.search(reply):
        return "markdown"
    allowed = _compact(allowed_text)
    if any(_compact(word) not in allowed for word in _LATIN_WORD.findall(reply)):
        return "latin"
    if verdict == "retry" and reply.count("？") + reply.count("?") > 1:
        return "questions"
    return ""
