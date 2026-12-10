"""Four focused routes through the main concept game."""

import re
import unicodedata
from collections import Counter


PRIMITIVE_WORDS = (
    "我、你、某人、某物、这、一样、别的；好、坏、大、小、多、少；想、知道、觉得、要；"
    "看、听；做、发生、动；有、活、死；之前、之后、很久、一会儿；在……里、在上面；"
    "不、也许、能；因为、如果、像。"
)

MODES = {
    "reverse": {
        "title": "反转",
        "focus": "从本性到种差出题，看别人怎样据此复原概念",
        "scene": "雾灯港的夜班码头",
        "steps": [
            ("藏题", "今晚你来掌灯，我摸黑猜。请在心里选一个所选范围内的词，词名自己留着。第一条线索怎样从它怎样起作用说起？",
             "把地点、颜色、名人都先搁开。试着说哪些人或东西一相遇，会发生怎样的事。",
             "题目归玩家。查第一条是否给出对象、关系或作用，避免猜谜底和代写；可接受概念的核心体验。"),
            ("收窄", "{guess} 现在再给一条线索，哪处差别能让我在近邻之间改判？",
             "找一个刚才那条也说得通的近邻。只补上两者真正不同的那一处。",
             "查有无新增的区分信息，保留玩家掌握谜底的权利；勿猜词或评判未揭晓的词。"),
            ("揭晓", "{guess} 揭晓吧，你心里选的原词是什么？",
             "可以只写词名。若同一个词有几种常见用法，补上你出题时想的那一种即可。",
             "接受玩家明示的词及义项，不按词库候选判定。玩家可以在同一答回说导师哪一猜猜中了。"),
            ("审线索", "回听你先后点起的两盏灯，哪一处最能帮我认出「{a3}」？",
             "试着撤下其中一条，再看还会误认成什么。",
             "用玩家揭晓的义项核对两条线索，具体指出哪条触及核心、哪条区分近邻，或哪个近邻还没排除。追问最多一处。"),
            ("造界", "现在由你领我上岛，岛民从没学过「{a3}」。此刻发生了什么，让一个岛民非弄懂它不可？",
             "只架一件事就够了：一个人要做什么，眼下卡在哪里。",
             "玩家亲自造界。找得到角色和利害即可入戏；可以写少量场景，勿代造。"),
            ("教居民", "我是这岛上的人。我遇上你说的那件事时，怎么用我熟悉的话认出「{a3}」？",
             "沿用那件事，说清先有什么、怎么变、最后凭哪一处判断。",
             "沿用玩家世界的角色和词语，围绕可模拟机制或边界挑一处毛病；尊重玩家选定的义项，不代讲。"),
            ("亲自铸名", "用你刚讲通的那一处差别，给「{a3}」铸一个岛民能带走的新名。",
             "先想名字里哪个字能告诉岛民它是一种事、关系或东西，再找哪个字能把近邻挡住。",
             "名字由玩家给出。若评审，只找属、种差、外延或偶性的一处问题；允许很短的自造词。"),
            ("试新名", "把「{a7}」借给另一个岛民用。在哪一种像它的事上，最能试出这个名字会不会误导人？",
             "想象对方只听过名字，没有听过你的解释。他会把什么也算进去？",
             "收一条辨别近邻的检验，能据此说明守住或修正的边界即可。勿代铸成果。"),
        ],
        "answer_limits": {2: 36, 6: 16},
        "card_step": 6,
        "closing": "换一个出题对象试一次。把本性句和种差句分别读给同伴听，记下他的候选在哪一条之后变了。",
    },
    "primitive": {
        "title": "原初",
        "focus": "用朴素小词解开复杂概念，找出解释触底处",
        "scene": "编目员千页的失语档案馆",
        "uses_concept": True,
        "steps": [
            ("借小词", "千页的词柜落了锁，只剩一张小词表。" + PRIMITIVE_WORDS +
             " 可以借必要的口语虚词，也可以指着眼前的人和东西叫它们「这个」「那个人」。眼前这事是「{term}」的一例。{example} "
             "怎么只用小词，讲清它怎样发生？",
             "先把眼前的东西叫作「这个」和「别的」，再试「如果这个……，之后……」。",
             "按小词表约束解释，容许必要的口语虚词和指认；只挑一个仍悬空的概念追问。适用义项为 {definition}"),
            ("再往下拆", "千页指着你的话想照着做。哪一处最容易卡住他，你会怎样用小词或眼前的动作重讲那一处？",
             "找一个好像很普通、却还需要解释的词。把它换成「某人做什么」或「之前……之后……」。",
             "优先从玩家原话中选一个高阶概念；若已经贴近小词表，可把指认改为时间或条件关系以测试清楚程度。"),
            ("试边界", "千页又翻到这一页。{boundary} 你能只用小词说清，哪一处让他改判吗？",
             "让两幕尽量一样，只说哪件事先后不同、哪两样东西有无联系，或者哪件事没有发生。",
             "区分眼前的一例和近邻，检查适用边界和解释是否依靠未展开的高阶词。回答可以短。"),
            ("指给人看", "柜上还有一枚空签。你刚才用了哪个已经很难再拆的小词，会怎么指给千页看？",
             "试着从「一样」「看」「之前」这类小词挑一个。想想用哪两个动作或画面能让别人领会它。",
             "把触底处和停下来的理由交给玩家判断。接受不同小词与合理的指认，无须宣布某个小词绝对不可拆。"),
            ("亲自铸名", "词柜打开前，千页要记住你的说法。你想从那几个小词里挑什么给「{term}」铸个新名？",
             "找一个字表示正在看的事，再找一个字记住让千页改判的差别。",
             "检查是否是玩家给出的短名，允许短词。可指出称呼是否帮忙记住核心或边界，勿代铸。"),
        ],
        "answer_limits": {4: 16},
        "card_step": 4,
        "closing": "再找一个常用大词，先用小词讲它发生的样子。请同伴指出哪里还需要手势、实物或一幕演出来的事。",
    },
    "chain": {
        "title": "连锁",
        "focus": "沿解释里的难词递归下沉，再带着结果回到原题",
        "scene": "工匠铜铃的木匠工坊",
        "uses_concept": True,
        "steps": [
            ("系第一结", "铜铃把「{term}」从工坊墙上摘了下来。{example} 你会怎样给铜铃讲清这件事为什么算？"
             " 写完请用「」圈一个他可能还听不懂的短词。",
             "先说在什么情况下发生了什么变化，再圈出那句里最需要别人已经懂的词。",
             "在 {definition} 这个义项内找得到机制即可。优先请玩家圈一个自己刚用过的难词，为递归拆解准备。"),
            ("剪掉一环", "铜铃又取下了{first_hinge}这枚词签。你怎样用更容易听懂的话把它拆开？"
             " 如果新的说法里还有个得先弄懂的短词，也用「」圈出来。",
             "把刚取下的词当空格，试着说在什么事上会用它、你看到了哪两样东西怎样联系。",
             "只评上一答选出的难词怎样变得可观察或可模拟。若新难词仍未落地，留给下一回合继续。"),
            ("走到地面", "再往下看{second_hinge}。你会怎么用一步动作或眼前两样东西，把要点演给铜铃看？",
             "可以把要点变成两幕，只在第二幕动一样东西。若已经触底，就让铜铃看它们哪里一样、哪里不同。",
             "沿玩家上一答里的依赖继续；如果玩家已触及朴素概念，接受具体的指认，允许在这里停止下沉。"),
            ("接回原词", "铜铃把摘下的词签翻面。怎样把你刚拆出来的动作或关系带回去，重新讲通「{term}」？",
             "回看第一答，把圈起来的短词换成后边拆出来的意思，其余还管用的部分保留。",
             "查玩家有无把具体判断或过程带回整体解释，有没有出现未解决的循环。勿写最终讲稿。"),
            ("再拉一拉", "铜铃找来试绳结的近邻。{boundary} 你刚接回去的说法在哪一处能区分这件事？",
             "把这件事和开场摆在一起。只动的一处在你拆出的哪一环？",
             "让上一答的解释经受一个真实边界检查。接受有理由的修订或对边界的保留。"),
            ("亲自铸名", "现在绳结都接好了。你愿意拿其中哪两个要紧的意思，铸成「{term}」的新名？",
             "试着保留一个让人知道它是哪一类的字，再配上刚才过边界时最要紧的那层意思。",
             "玩家亲自提供新名。只点评类属和种差是否来自他的链条。"),
        ],
        "answer_limits": {5: 16},
        "card_step": 5,
        "closing": "下一次有人回你一句「这我听不懂」，圈出绊住他的那个词。拆通一层，就试着把它接回原来那句话。",
    },
    "specialty": {
        "title": "专场",
        "focus": "在同一范畴连续辨认三个概念，归纳共用的辨别办法",
        "scene": "编目员千页的三格档案柜",
        "uses_concept": True,
        "steps": [
            ("第一格", "千页把同一范畴的三张词签摊开。先看「{term}」。{example} 对照这一幕。{boundary} "
             "哪处差别决定这两幕不能归在一起？",
             "先把相似的结果留着，只找你拿来改判的条件、位置或关系。",
             "本格只检验 {term}，义项 {definition}。比较该正例与近邻，锁定一个有辨别力的差别。"),
            ("第二格", "第二格是「{term2}」。{example2} 近邻在这儿。{boundary2} 你在第一格用的辨别办法，换到这一格要看什么？",
             "沿用第一格的问法，再把对象换掉。哪里需要换个问法，就说说哪一处逼你改。",
             "本格换一个概念。要求辨认 {term2} 自己的正反例依据，不强求能沿用第一格的办法。"),
            ("第三格", "最后一格是「{term3}」。{example3} 这张却可能放错。{boundary3} 如果千页只准你查一处，你会查哪处？",
             "把你前两格看过的条件或关系摆出来，有哪个能决定这一格的归属？",
             "接纳锁定 {term3} 边界的理由；可以与前格共用问法，但须明确这里实际核对什么。"),
            ("并桌比较", "千页抽走词签，把「{term}」「{term2}」「{term3}」的记录并排放着。你会先问哪一个问题来给它们归档？",
             "问法可以共用，答案可以各不同。试着让同一个问题填三个不同的空。",
             "比较三个实练概念的共享辨别问法与各自判据，接受玩家发现的不同路径。只圈一处抽象过度或过于狭窄的问题。"),
            ("换件新案", "码头送来第四张空签。你会写怎样一个新例子，来检验刚才那一问真能区分其中两格？",
             "选两格借同一个背景。动一处细节，就看那一问的答案会不会变。",
             "接受玩家新设的一对案例或一个可反转的情境。检验问题有无产生不同判断，不补写玩家没给的新例。"),
            ("亲自铸名", "千页要给第一格换签。经过三格对照，你会给「{term}」铸什么新名，让后来人知道它该进哪一格？",
             "从第一格专有的判据借一部分，把同范畴里听上去会混淆的词留在门外。",
             "只收玩家自造的词。评价它有没有压进第一格的核心差别，不代铸。"),
        ],
        "answer_limits": {5: 16},
        "card_step": 5,
        "closing": "在同一范畴找第四个概念，让三格共用的问法再跑一次。记下它在哪一种近邻上需要换问法。",
    },
}


def _clue_fragments(value):
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return re.findall(r"[\u3400-\u9fff]+|[a-z0-9]+", normalized)


def _clue_features(value):
    fragments = _clue_fragments(value)
    return {
        fragment[start:start + width]
        for fragment in fragments
        for width in range(2, min(6, len(fragment)) + 1)
        for start in range(len(fragment) - width + 1)
    } | {fragment for fragment in fragments if fragment.isascii()}


def reverse_guess(rows, clues):
    """Make a tentative local guess using only scoped cards and clues the player gave."""
    if not clues:
        return "我等你的第一盏灯。"

    cards = [(row, _clue_features("，".join((
        row["term"], *row.get("aliases", []), row.get("definition", ""),
        row.get("clue", ""), row.get("example", ""), *row.get("objects", []),
    )))) for row in rows]
    frequencies = Counter(feature for _, features in cards for feature in features)
    recent = _clue_features(clues[-1])
    prior = _clue_features("。".join(clues[:-1])) - recent
    ranked = []
    for row, features in cards:
        matching = features & recent
        older = features & prior
        evidence = sorted(matching or older, key=lambda word: (frequencies[word], -len(word), word))
        if not evidence:
            continue
        # Overlapping substrings of the same phrase should not count as separate cues.
        anchors = []
        for word in evidence:
            if all(word not in anchor and anchor not in word for anchor in anchors):
                anchors.append(word)
            if len(anchors) == 3:
                break
        score = sum(len(word) * (2 if word in matching else 1) / frequencies[word] for word in anchors)
        ranked.append((score, row["term"], anchors[0], bool(matching)))
    ranked.sort(reverse=True)

    if not ranked or ranked[0][0] < 2:
        return "我还拿不准，手边这几张词卡里缺一处能与线索对上的差别。"

    score, term, evidence, recent_match = ranked[0]
    opener = "这一条" if len(clues) > 1 and recent_match else "你的线索"
    guess = f"{opener}里的「{evidence}」让我先想到「{term}」。"
    if len(ranked) > 1:
        runner_score, neighbor, _, _ = ranked[1]
        if runner_score >= score * 0.4:
            return guess + f"我也还没排除「{neighbor}」。"
    return guess + "这是我暂时的一猜。"


_QUOTED_HINGE = re.compile(r"[「『“]([^」』”\n]{1,12})[」』”]")


def chain_hinges(answers, row):
    """Find hinges in successive learner explanations without attributing words they never used."""
    def choose(answer, avoid, fallback):
        marked = (word.strip() for word in _QUOTED_HINGE.findall(answer))
        cues = re.findall(r"[\u3400-\u9fff]{2,5}", row.get("definition", ""))
        for word in (*marked, *cues):
            if word and word in answer and word not in avoid:
                return word
        return fallback

    first_fallback = "你刚说法里最难懂的那个词"
    first = choose(answers[0], {row["term"]}, first_fallback) if answers else first_fallback
    second_fallback = "你刚讲过、还需要当面比划的那一处"
    second = choose(answers[1], {row["term"], first}, second_fallback) if len(answers) > 1 else second_fallback
    return {
        "first_hinge": first if first == first_fallback else f"「{first}」",
        "second_hinge": second if second == second_fallback else f"「{second}」",
    }
