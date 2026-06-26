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
