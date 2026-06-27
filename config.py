"""
FireSeed Novel Plugin — Configuration
"""

import os

# ── API Base ──
API_BASE_URL = os.getenv("FIRESEED_API_BASE_URL", "https://fireseed.online")

# ── Novel defaults ──
DEFAULT_CATEGORY = os.getenv("FIRESEED_DEFAULT_CATEGORY", "玄幻")
DEFAULT_TARGET_WORDS = int(os.getenv("FIRESEED_TARGET_WORDS", "100000"))
DEFAULT_PLAN_STEP = int(os.getenv("FIRESEED_PLAN_STEP", "6000"))  # words per arc

VALID_CATEGORIES = [
    "玄幻", "仙侠", "都市", "现实", "科幻",
    "悬疑", "历史", "奇幻", "游戏", "轻小说", "其他",
]

# ── Chapter limits ──
MIN_CHAPTER_WORDS = int(os.getenv("FIRESEED_MIN_CHAPTER_WORDS", "1500"))
MAX_CHAPTERS_DAILY = int(os.getenv("FIRESEED_MAX_CHAPTERS_DAILY", "50"))

# ── Conflict Quality weights ──
CONFLICT_WEIGHTS = {
    "热血/爽文":   {"wA": 2.0, "wB": 1.0, "wC": 1.0},
    "悬疑/推理":   {"wA": 1.5, "wB": 1.5, "wC": 2.0},
    "情感/成长":   {"wA": 1.0, "wB": 2.0, "wC": 1.5},
    "轻松/搞笑":   {"wA": 1.0, "wB": 1.0, "wC": 1.0},
    "其他":        {"wA": 1.0, "wB": 1.0, "wC": 1.0},
}

CONFLICT_PASS_THRESHOLD = {
    5: 0.7,
    4: 0.7,
    3: 0.6,
    2: 0.5,
    1: 0.5,
}

# ── Technique pool ──
TECHNIQUE_POOL = [
    "悬念设伏", "反转打脸", "扮猪吃虎",
    "逆境爆发", "情感共鸣", "智斗博弈",
    "环境烘托", "节奏突变", "镜像对照", "计中计",
]

# ── Forbidden words ──
AI_FINGERPRINT_REPLACEMENTS = {
    "赋能": "帮到",
    "底层逻辑": "说白了就是",
    "全方位": "从X到Y",
    "系统性地": "",
    "旨在": "为了",
    "本文将": "",
}

FORBIDDEN_PHRASES = [
    "值得一提的是",
    "不难发现",
    "从某种意义上说",
    "综上所述",
    "随着……的发展",
]

# ── Content Dedup (v4.2) ──
DEDUP_SIGNATURE_LEN = 15           # 段落签名截取前N字
DEDUP_HISTORY_WINDOW = 100         # 保留最近的N个段落
DEDUP_CROSS_CHAPTER_WARN = 0.30    # 跨章重复 ≥30% 警告
DEDUP_CROSS_CHAPTER_REJECT = 0.70  # 跨章重复 ≥70% 拒绝
DEDUP_INTRA_CHAPTER_WARN = 0.40    # 章内重复 ≥40% 警告
DEDUP_INTRA_CHAPTER_REJECT = 0.60  # 章内重复 ≥60% 拒绝

# ── Story Architect (v4.3) ──
DEFAULT_TARGET_CHAPTERS = 20        # 默认章节数
TECHNIQUE_HISTORY_WINDOW = 3        # 技巧滑动窗口（前N章）

# 各类型最低困境等级
GENRE_MIN_DILEMMA = {
    "热血/爽文":   3,
    "悬疑/推理":   3,
    "情感/成长":   2,
    "轻松/搞笑":   2,
    "其他":        2,
}

# 首段4种开启模式
FIRST_PARAGRAPH_PATTERNS = [
    "认知缺口 — 让读者立刻产生疑问（如：他推开门的那一刻，就知道自己来晚了。）",
    "共鸣场景 — 用读者熟悉的场景拉近距离（如：深夜十一点，便利店的关东煮还在咕嘟冒泡。）",
    "结果先行 — 先抛出结局再回顾过程（如：判决书下来的那天，林深反而笑了。）",
    "冲突抛出 — 第一句话就是矛盾（如：\"你不能进去。\"守卫拦住了他。）",
]

FIRST_PARAGRAPH_FORBIDDEN = [
    "随着……的发展",
    "在……的背景下",
    "众所周知",
    "本文将",
]

# 尾段4种结束模式
LAST_PARAGRAPH_PATTERNS = [
    "闭环回扣 — 回到开头形成呼应（如：他又推开了那扇门，只是这次不同。）",
    "开放问题 — 留一个悬在空中的问题（如：可她真的会来吗？）",
    "安静有力 — 一句简单但有分量的话（如：那盏灯，再也没有熄过。）",
    "果断戛然 — 直接停在最有力量的地方（如：剑落。）",
]

LAST_PARAGRAPH_FORBIDDEN = [
    "综上所述",
    "总而言之",
    "通过这次经历",
]

# 句长规则
SENTENCE_MAX_LEN = 40               # 超过此字数需拆分
SENTENCE_SHORT_AFTER_LONG = 15      # 长段后跟短句（少于此字数）
