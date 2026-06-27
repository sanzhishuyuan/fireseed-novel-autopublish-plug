"""
FireSeed Novel Plugin — Story Architect (v4.3)

故事规划引擎：从一句话创意出发，自动生成完整创作蓝图。
全算法化，无需外部LLM调用。

现实原型: 出版社编辑部（总编 + 大纲师）
映射角色: DilemmaCalibrator / InstanceMatrixGenerator /
          CharacterDensityGenerator / StoryArchitect / ChapterPlanner
"""

import random
import json
from dataclasses import dataclass, field

# ── Import config (compatible with standalone and plugin modes) ──
try:
    from . import config as _cfg
except ImportError:
    import config as _cfg


# ══════════════════════════════════════════════════
# Data Classes
# ══════════════════════════════════════════════════


@dataclass
class CharacterBio:
    name: str = ""
    role: str = ""        # protagonist / ally / mentor / antagonist / npc / extra
    arc: str = ""         # 角色成长弧一句话
    trait: str = ""       # 性格关键词2-3个
    backstory: str = ""   # 背景一句话


@dataclass
class ChapterEntry:
    number: int = 0
    title: str = ""
    dilemma_level: int = 3
    core_event: str = ""         # 核心事件一句话
    emotional_arc: str = ""      # 情感曲线（起/承/转/合）
    dominant_type: str = ""      # 主导冲突类型: 外部对抗/内心挣扎/规则突破/均衡型
    scene_count: int = 3
    word_target: int = 1500


@dataclass
class NovelOutline:
    outline_id: str = ""
    title: str = ""
    core_idea: str = ""
    genre: str = "其他"
    dilemma_level: int = 3
    total_chapters: int = 20
    weights: dict = field(default_factory=lambda: {"wA": 1.0, "wB": 1.0, "wC": 1.0})
    technique_history: list = field(default_factory=list)
    characters: list = field(default_factory=list)       # list[CharacterBio]
    chapters: list = field(default_factory=list)         # list[ChapterEntry]
    created_at: str = ""

    def to_dict(self) -> dict:
        """Serialize to dict for storage."""
        return {
            "outline_id": self.outline_id,
            "title": self.title,
            "core_idea": self.core_idea,
            "genre": self.genre,
            "dilemma_level": self.dilemma_level,
            "total_chapters": self.total_chapters,
            "weights": self.weights,
            "technique_history": self.technique_history,
            "characters": [
                {"name": c.name, "role": c.role, "arc": c.arc,
                 "trait": c.trait, "backstory": c.backstory}
                for c in self.characters
            ],
            "chapters": [
                {"number": ch.number, "title": ch.title,
                 "dilemma_level": ch.dilemma_level, "core_event": ch.core_event,
                 "emotional_arc": ch.emotional_arc, "dominant_type": ch.dominant_type,
                 "scene_count": ch.scene_count, "word_target": ch.word_target}
                for ch in self.chapters
            ],
            "created_at": self.created_at,
        }

    @staticmethod
    def from_dict(d: dict) -> "NovelOutline":
        outline = NovelOutline()
        outline.outline_id = d.get("outline_id", "")
        outline.title = d.get("title", "")
        outline.core_idea = d.get("core_idea", "")
        outline.genre = d.get("genre", "其他")
        outline.dilemma_level = d.get("dilemma_level", 3)
        outline.total_chapters = d.get("total_chapters", 20)
        outline.weights = d.get("weights", {"wA": 1.0, "wB": 1.0, "wC": 1.0})
        outline.technique_history = d.get("technique_history", [])
        outline.characters = [
            CharacterBio(**c) for c in d.get("characters", [])
        ]
        outline.chapters = [
            ChapterEntry(**ch) for ch in d.get("chapters", [])
        ]
        outline.created_at = d.get("created_at", "")
        return outline


@dataclass
class ScenePlan:
    order: int = 0
    description: str = ""       # 场景描述
    characters: str = ""        # 出场角色
    emotion: str = ""           # 情感基调
    word_target: int = 500
    is_key_scene: bool = False  # 是否主场景（占60%篇幅）


@dataclass
class ChapterPlan:
    chapter_number: int = 0
    outline_id: str = ""
    dilemma_level: int = 3
    technique: str = ""
    technique_d: int = 1
    task_type: str = ""           # 推进主线 / 深化人物 / 设置悬念 / 情感释放 / 过渡
    reader_state: str = ""        # 读者已知道什么 + 情绪位置
    perspective: str = ""         # 说话视角
    scenes: list = field(default_factory=list)  # list[ScenePlan]
    word_target: int = 1500

    def to_scaffold_text(self) -> str:
        """生成给Agent读的脚手架文本。"""
        lines = []
        lines.append("╔" + "═" * 53 + "╗")
        lines.append(f"║ 📋 第{self.chapter_number}章 创作脚手架")
        lines.append("╚" + "═" * 53 + "╝")
        lines.append("")
        lines.append(f"【困境等级】{self.dilemma_level}/5")
        lines.append(f"【推荐技巧】{self.technique}（D={self.technique_d}）" +
                     (" ⚠️ 技巧冷却中" if self.technique_d > 1 else ""))
        lines.append("")
        lines.append("【感知层指引】")
        lines.append(f"  ① 本章任务：{self.task_type}")
        lines.append(f"  ② 读者状态：{self.reader_state}")
        lines.append(f"  ③ 推荐视角：{self.perspective}")
        lines.append("")
        lines.append(f"【场景分解】（本章目标：{self.word_target}字）")

        # Table header
        lines.append("┌──────────────────────────────────┬───────┬───────┐")
        lines.append("│ 场景                             │ 字数   │ 关键  │")
        lines.append("├──────────────────────────────────┼───────┼───────┤")

        for s in self.scenes:
            desc_short = s.description[:28] + "…" if len(s.description) > 28 else s.description
            key = "⭐主" if s.is_key_scene else "  "
            lines.append(f"│ {desc_short:<28s} │ {s.word_target:>5d} │ {key}   │")

        lines.append("└──────────────────────────────────┴───────┴───────┘")
        lines.append("")
        lines.append("【首段规则】从以下模式中选择一种：")
        for p in _cfg.FIRST_PARAGRAPH_PATTERNS[:2]:
            lines.append(f"  • {p}")
        lines.append("  ❌ 禁用：以「随着……的发展」等开头")
        lines.append("")
        lines.append("【尾段规则】从以下模式中选择一种：")
        for p in _cfg.LAST_PARAGRAPH_PATTERNS[:2]:
            lines.append(f"  • {p}")
        lines.append("  ❌ 禁用：「综上所述」等总结句式")
        lines.append("")
        lines.append("【写前自评】")
        lines.append("  □ 困境等级：___/5（应与指引一致）")
        lines.append("  □ A（对手对抗）预期值：___/3  依据：___")
        lines.append("  □ B（内心挣扎）预期值：___/3  依据：___")
        lines.append("  □ C（规则突破）预期值：___/3  依据：___")
        lines.append("")

        return "\n".join(lines)


# ══════════════════════════════════════════════════
# DilemmaCalibrator — 困境等级决策树
# ══════════════════════════════════════════════════


class DilemmaCalibrator:
    """四问决策树判定核心困境等级 1-5。"""

    # 各类型最低等级
    _GENRE_MIN = {
        "热血/爽文": 3,
        "悬疑/推理": 3,
        "情感/成长": 2,
        "轻松/搞笑": 2,
        "其他": 2,
    }

    @classmethod
    def calibrate(cls, genre: str = "其他",
                  can_more_info: bool = True,
                  can_more_resource: bool = True,
                  can_wait: bool = True,
                  can_self_sacrifice: bool = True) -> int:
        """
        决策树执行：
        Q1 通过获得更多信息可以解决？→是→1，否→Q2
        Q2 通过获得更多资源可以解决？→是→2，否→Q3
        Q3 通过等待拖延可以解决？→是→3，否→Q4
        Q4 通过牺牲自己可以保全？→是→4，否→5
        """
        if can_more_info:
            level = 1
        elif can_more_resource:
            level = 2
        elif can_wait:
            level = 3
        elif can_self_sacrifice:
            level = 4
        else:
            level = 5

        # 校验：是否达到该类型最低等级
        min_level = cls._GENRE_MIN.get(genre, 2)
        if level < min_level:
            level = min_level

        return level

    @classmethod
    def auto_calibrate(cls, core_idea: str, genre: str) -> int:
        """
        自动判定困境等级（根据核心创意关键词）。
        完全算法化，通过关键词匹配估算各问题答案。
        """
        idea_lower = core_idea.lower()

        # Q1: 有"找到/发现/调查/寻找"等搜索类关键词？→ 可通过信息解决
        info_keywords = ["找到", "发现", "寻找", "调查", "搜索", "查明", "破解"]
        can_more_info = any(k in core_idea for k in info_keywords)

        # Q2: 有"资源/金钱/权力/力量"等资源类关键词？→ 可通过资源解决
        resource_keywords = ["资源", "金钱", "赚钱", "权力", "力量", "修炼", "变强"]
        can_more_resource = any(k in core_idea for k in resource_keywords)

        # Q3: 有"等待/坚持/守候/忍耐"等时间类关键词？→ 可通过等待解决
        wait_keywords = ["等待", "坚持", "守候", "忍耐", "潜伏", "蛰伏"]
        can_wait = any(k in core_idea for k in wait_keywords)

        # Q4: 有"牺牲/献身/奉献/拯救"等牺牲类关键词？→ 可通过牺牲解决
        sacrifice_keywords = ["牺牲", "献身", "奉献", "拯救", "舍己", "毁灭"]
        can_self_sacrifice = any(k in core_idea for k in sacrifice_keywords)

        level = cls.calibrate(genre, can_more_info, can_more_resource,
                              can_wait, can_self_sacrifice)

        # 如关键词不足，根据genre设定有意义的默认值
        min_level = cls._GENRE_MIN.get(genre, 2)
        return max(level, min_level)


# ══════════════════════════════════════════════════
# InstanceMatrixGenerator — 副本矩阵/章节规划
# ══════════════════════════════════════════════════


class InstanceMatrixGenerator:
    """生成副本矩阵（章节难度曲线 + 核心事件分配）。"""

    # 难度星级映射到困境等级
    _STAR_TO_DILEMMA = {1: 2, 2: 3, 3: 4, 4: 4, 5: 5}

    # 主导冲突类型池
    _DOMINANT_TYPES = ["外部对抗型", "内心挣扎型", "规则突破型", "均衡型"]

    @classmethod
    def generate(cls, total_chapters: int, core_dilemma: int,
                 genre: str = "其他") -> list[ChapterEntry]:
        """
        生成章节列表。

        难度分布：
          - 前 25%: 1-2星（低难度，建立世界观）
          - 中 50%:  2-4星（递增难度，核心冲突展开）
          - 后 25%:  3-5星（高潮迭起，最终对决）
        """
        chapters = []

        # 情感弧参考（按章节比例轮转）
        emotions = ["起", "承", "转", "合", "起", "承", "转", "合",
                    "起", "承", "转", "合", "起", "承", "转", "合",
                    "起", "承", "转", "合"]

        for i in range(total_chapters):
            progress = (i + 1) / total_chapters

            # 难度曲线
            if progress <= 0.25:
                # 前25%: 1-2星
                stars = 1 if i < total_chapters * 0.125 else 2
            elif progress <= 0.75:
                # 中间50%: 2-4星，递增
                mid_progress = (progress - 0.25) / 0.5  # 0~1
                stars = 2 + int(mid_progress * 2)
                stars = min(stars, 4)
            else:
                # 后25%: 3-5星
                late_progress = (progress - 0.75) / 0.25  # 0~1
                stars = 3 + int(late_progress * 2)
                stars = min(stars, 5)

            dilemma = cls._STAR_TO_DILEMMA.get(stars, core_dilemma)
            # 困境等级不低于核心等级-1
            dilemma = max(dilemma, core_dilemma - 1)

            # 主导冲突类型：轮转，高潮章偏向外部对抗
            if stars >= 4 and progress > 0.7:
                dom_type = "外部对抗型"
            elif stars <= 2 and progress < 0.3:
                dom_type = random.choice(["均衡型", "内心挣扎型"])
            else:
                dom_type = random.choice(cls._DOMINANT_TYPES)

            # 字数分配：高潮章多一些
            base_words = _cfg.MIN_CHAPTER_WORDS
            if stars >= 4:
                word_target = base_words + 300
            elif stars <= 2:
                word_target = base_words
            else:
                word_target = base_words + 150

            entry = ChapterEntry(
                number=i + 1,
                title=f"第{i + 1}章",
                dilemma_level=dilemma,
                core_event="",
                emotional_arc=emotions[i % len(emotions)],
                dominant_type=dom_type,
                scene_count=3 if stars >= 3 else 2,
                word_target=word_target,
            )
            chapters.append(entry)

        return chapters


# ══════════════════════════════════════════════════
# CharacterDensityGenerator — 人物密度图
# ══════════════════════════════════════════════════


class CharacterDensityGenerator:
    """生成 L1/L2/L3 人物密度。"""

    # 各类型主角默认模板
    _PROTAGONIST_TEMPLATES = {
        "热血/爽文": {"trait": "坚韧不拔, 不甘平庸", "arc": "从底层崛起，开创属于自己的时代"},
        "悬疑/推理": {"trait": "敏锐观察, 理性至上", "arc": "在追查真相的过程中直面自己的黑暗"},
        "情感/成长": {"trait": "敏感内向, 善良纯粹", "arc": "在挫折中学会爱与被爱"},
        "轻松/搞笑": {"trait": "乐观豁达, 脑回路清奇", "arc": "用轻松态度化解人生难题"},
        "其他": {"trait": "普通但不平庸", "arc": "经历考验后完成自我蜕变"},
    }

    # L1核心层模板（固定4个角色坑位）
    _L1_ROLES = [
        {"role": "protagonist", "label": "主角"},
        {"role": "ally", "label": "核心盟友"},
        {"role": "mentor", "label": "导师/引路人"},
        {"role": "antagonist", "label": "主要对手"},
    ]

    # 路人名字池（40个随机中文名）
    _SURNAMES = ["林", "陈", "李", "王", "张", "刘", "赵", "周", "吴", "徐",
                 "孙", "马", "朱", "胡", "郭", "何", "高", "罗", "郑", "梁"]
    _GIVEN_NAMES_1 = ["明", "华", "强", "伟", "磊", "军", "勇", "杰", "涛", "斌",
                      "鹏", "飞", "宇", "峰", "浩", "文", "博", "辉", "洋", "超"]
    _GIVEN_NAMES_2 = ["静", "芳", "婷", "雪", "琳", "萍", "红", "玲", "燕", "丽",
                      "敏", "娜", "茜", "颖", "萌", "文", "洁", "慧", "云", "瑶"]

    # 路人台词池
    _EXTRAS_LINES = [
        "你确定要这么做？",
        "我早就说过了，你不听。",
        "那个方向，去不得。",
        "等一下，有动静。",
        "快走！我来断后。",
        "这不是你该来的地方。",
        "难道……那是真的？",
        "又来了一个送死的。",
        "你身上有熟悉的气息。",
        "在这条路上，没人能回头。",
    ]

    # 路人动作池
    _EXTRAS_ACTIONS = [
        "握紧了手中的武器",
        "皱着眉头打量来人",
        "低头快步走过",
        "在角落里擦拭刀刃",
        "抬头看了看天色",
        "把什么东西藏进了袖口",
        "啐了一口唾沫",
        "抱着手臂靠在墙上",
        "叹了口气转身离开",
        "摸了摸腰间的令牌",
    ]

    # 路人细节池
    _EXTRAS_DETAILS = [
        "袖口磨损严重，显然常年劳作",
        "腰间挂着一个褪色的铃铛",
        "左手少了一根手指",
        "身上有一股草药味",
        "眼神飘忽不定",
        "走路一瘸一拐",
        "嘴角有一颗痣",
        "指甲缝里有泥土",
        "声音沙哑得像砂纸",
        "眉间有一道疤",
    ]

    @classmethod
    def _random_name(cls) -> str:
        s = random.choice(cls._SURNAMES)
        g = random.choice(cls._GIVEN_NAMES_1 + cls._GIVEN_NAMES_2)
        return s + g

    @classmethod
    def generate_l1_characters(cls, genre: str = "其他") -> list[CharacterBio]:
        """生成L1核心层4个角色。"""
        tmpl = cls._PROTAGONIST_TEMPLATES.get(genre, cls._PROTAGONIST_TEMPLATES["其他"])

        chars = []
        for r in cls._L1_ROLES:
            if r["role"] == "protagonist":
                c = CharacterBio(
                    name=cls._random_name(),
                    role="protagonist",
                    trait=tmpl["trait"],
                    arc=tmpl["arc"],
                    backstory="待定",
                )
            elif r["role"] == "ally":
                c = CharacterBio(
                    name=cls._random_name(),
                    role="ally",
                    trait="忠诚可靠, 互补型",
                    arc="与主角共同成长，关键时刻挺身而出",
                    backstory="与主角有深厚渊源",
                )
            elif r["role"] == "mentor":
                c = CharacterBio(
                    name=cls._random_name(),
                    role="mentor",
                    trait="深不可测, 话中有话",
                    arc="在合适的时机引导主角，但有自己的目的",
                    backstory="经历过主角将要面对的考验",
                )
            else:  # antagonist
                c = CharacterBio(
                    name=cls._random_name(),
                    role="antagonist",
                    trait="强大的对手, 合理的动机",
                    arc="从纯粹对抗到互相理解，或走向彻底的毁灭",
                    backstory="其行为背后有深刻的理由",
                )
            chars.append(c)
        return chars

    @classmethod
    def generate_l2_characters(cls, chapter_count: int) -> list[CharacterBio]:
        """生成L2副本层：每章1个NPC + 1个迷你BOSS。"""
        chars = []
        for i in range(chapter_count * 2):
            c = CharacterBio(
                name=cls._random_name(),
                role="npc" if i % 2 == 0 else "mini_boss",
                arc=f"第{i // 2 + 1}章的关键人物",
                trait=random.choice(["热情", "冷漠", "狡诈", "诚实", "神秘"]),
                backstory=f"在章节中扮演{ '帮助者' if i % 2 == 0 else '阻碍者' }角色",
            )
            chars.append(c)
        return chars

    @classmethod
    def generate_l3_characters(cls, chapter_count: int) -> list[CharacterBio]:
        """生成L3路人层：每章3个有名有姓的路人。"""
        chars = []
        for i in range(chapter_count * 3):
            c = CharacterBio(
                name=cls._random_name(),
                role="extra",
                trait="",
                arc="",
                backstory=f"{random.choice(cls._EXTRAS_LINES)} "
                          f"{random.choice(cls._EXTRAS_ACTIONS)}。"
                          f"{random.choice(cls._EXTRAS_DETAILS)}",
            )
            chars.append(c)
        return chars


# ══════════════════════════════════════════════════
# StoryArchitect — 统筹引擎
# ══════════════════════════════════════════════════


class StoryArchitect:
    """完整故事规划引擎。"""

    # 用类变量 计数器 生成唯一ID
    _counter = 0

    @classmethod
    def _next_id(cls) -> str:
        cls._counter += 1
        return f"ol_{cls._counter:04d}"

    @classmethod
    def generate_outline(cls, core_idea: str,
                         genre: str = "其他",
                         target_chapters: int = 0,
                         title: str = "") -> NovelOutline:
        """
        从一句话核心创意生成完整创作蓝图。

        Args:
            core_idea: 一句话核心创意
            genre: 作品类型
            target_chapters: 目标章节数（0=自动计算）
            title: 作品标题（空=从创意提取）

        Returns:
            NovelOutline 完整大纲
        """
        if target_chapters <= 0:
            target_chapters = _cfg.DEFAULT_TARGET_CHAPTERS

        # Step 1: 困境等级
        dilemma = DilemmaCalibrator.auto_calibrate(core_idea, genre)

        # Step 2: 权重配置
        weights = dict(_cfg.CONFLICT_WEIGHTS.get(genre, _cfg.CONFLICT_WEIGHTS["其他"]))

        # Step 3: 副本矩阵
        chapters = InstanceMatrixGenerator.generate(target_chapters, dilemma, genre)

        # Step 4: 人物密度
        l1_chars = CharacterDensityGenerator.generate_l1_characters(genre)
        l2_chars = CharacterDensityGenerator.generate_l2_characters(target_chapters)
        l3_chars = CharacterDensityGenerator.generate_l3_characters(target_chapters)

        outline = NovelOutline(
            outline_id=cls._next_id(),
            title=title or "未命名作品",
            core_idea=core_idea,
            genre=genre,
            dilemma_level=dilemma,
            total_chapters=target_chapters,
            weights=weights,
            characters=l1_chars + l2_chars,
            chapters=chapters,
        )

        return outline

    @classmethod
    def format_outline_text(cls, outline: NovelOutline) -> str:
        """生成给Agent读的大纲文本。"""
        lines = []
        lines.append("╔" + "═" * 53 + "╗")
        lines.append(f"║ 📖 创作蓝图")
        lines.append(f"║ {outline.title}")
        lines.append("╚" + "═" * 53 + "╝")
        lines.append("")
        lines.append(f"【核心创意】{outline.core_idea}")
        lines.append(f"【作品类型】{outline.genre}")
        lines.append(f"【困境等级】{outline.dilemma_level}/5")
        lines.append(f"【章节规划】共{outline.total_chapters}章")
        lines.append(f"【冲突权重】wA={outline.weights['wA']:.1f} "
                     f"wB={outline.weights['wB']:.1f} "
                     f"wC={outline.weights['wC']:.1f}")
        lines.append("")
        lines.append("【L1 核心人物】")
        for c in outline.characters:
            if c.role in ("protagonist", "ally", "mentor", "antagonist"):
                role_label = {"protagonist": "主角", "ally": "盟友",
                              "mentor": "导师", "antagonist": "对手"}.get(c.role, c.role)
                lines.append(f"  {role_label}：{c.name} — {c.trait}")
                lines.append(f"    成长弧：{c.arc}")

        lines.append("")
        lines.append("【章节列表】")
        lines.append(f"{'章':>3s} │ {'困境':>3s} │ {'类型':<10s} │ {'情感':<4s} │ {'字数':>5s} │ 事件")
        lines.append("─────┼─────┼──────────┼──────┼───────┼─────────────")
        for ch in outline.chapters:
            lines.append(
                f"{ch.number:>3d} │ {ch.dilemma_level:>3d} │ {ch.dominant_type:<10s} │ "
                f"{ch.emotional_arc:<4s} │ {ch.word_target:>5d} │ {ch.core_event or '(待定)'}"
            )

        lines.append("")
        lines.append(f"【人物总计】L1(4) + L2({outline.total_chapters * 2}) + L3({outline.total_chapters * 3}) = "
                     f"{4 + outline.total_chapters * 5}人")
        lines.append("")
        lines.append("💡 使用 fireseed_chapter_scaffold 获取单章创作脚手架")

        return "\n".join(lines)


# ══════════════════════════════════════════════════
# ChapterPlanner — 单章规划
# ══════════════════════════════════════════════════


class ChapterPlanner:
    """单章创作脚手架生成器。"""

    # 10种写作技巧（来自config）
    _TECHNIQUE_POOL = _cfg.TECHNIQUE_POOL

    # 任务类型池
    _TASK_TYPES = ["推进主线", "深化人物", "设置悬念", "情感释放", "过渡"]

    # 视角池
    _PERSPECTIVES = ["主角视角", "叙述者视角", "旁观者视角", "内心独白", "混合视角"]

    # 读者状态模板
    _READER_STATES = {
        1: "刚刚开始了解世界观，对一切充满好奇",
        2: "已经认识主要角色，对故事走向有了初步期待",
        3: "开始感受到核心冲突的张力，迫切想知道后续",
        4: "多线矛盾交织，读者紧张感和投入度达到高峰",
        5: "信息过载但欲罢不能，每个答案都带来新问题",
    }

    # 场景类型描述池（按主导冲突类型分配）
    _SCENE_TEMPLATES = {
        "外部对抗型": [
            "短兵相接的对峙",
            "实力悬殊的追逐",
            "暗流涌动的谈判",
            "精心策划的突袭",
        ],
        "内心挣扎型": [
            "深夜独白与自省",
            "面对过去的回忆",
            "两难选择的煎熬",
            "价值观的激烈碰撞",
        ],
        "规则突破型": [
            "发现隐藏的规则漏洞",
            "打破常规的创意解法",
            "在禁忌边缘试探",
            "重建新的秩序",
        ],
        "均衡型": [
            "日常中暗藏玄机",
            "对话中透露情报",
            "偶遇触发新线索",
            "平静下的暗涌",
        ],
    }

    @classmethod
    def suggest_technique(cls, technique_history: list[str]) -> tuple[str, int]:
        """
        推荐技巧（避免前3章重复）。
        Returns: (technique_name, d_value)
        """
        # 取前3章的技巧
        recent = technique_history[-_cfg.TECHNIQUE_HISTORY_WINDOW:] if technique_history else []

        # 找不在近期使用列表中的技巧
        available = [t for t in cls._TECHNIQUE_POOL if t not in recent]

        if available:
            chosen = random.choice(available)
            d = 1  # 未在滑动窗口内使用，D=1
        else:
            # 所有技巧都在冷却中，选最近使用时间最长的
            used_set = set(cls._TECHNIQUE_POOL)
            # 如果全部冷却，随机选一个，D=2
            chosen = random.choice(cls._TECHNIQUE_POOL)
            d = 2

        return chosen, d

    @classmethod
    def plan_chapter(cls, outline: NovelOutline,
                     chapter_number: int) -> ChapterPlan:
        """
        为指定章节生成创作脚手架。

        Args:
            outline: 大纲
            chapter_number: 章号（1-based）

        Returns:
            ChapterPlan 单章规划
        """
        # 找到本章的大纲条目
        entry = None
        for ch in outline.chapters:
            if ch.number == chapter_number:
                entry = ch
                break

        if not entry:
            # 如果超出已有规划范围，使用合理的默认值
            dilemma = outline.dilemma_level
            dom_type = "均衡型"
            word_target = _cfg.MIN_CHAPTER_WORDS
            emotion = "起"
        else:
            dilemma = entry.dilemma_level
            dom_type = entry.dominant_type
            word_target = entry.word_target
            emotion = entry.emotional_arc

        # 技巧推荐
        technique, d = cls.suggest_technique(outline.technique_history)

        # 任务类型：根据情感弧和进度来定
        progress = chapter_number / max(outline.total_chapters, 1)
        if emotion == "起":
            task = "推进主线"
        elif emotion == "承":
            task = "深化人物"
        elif emotion == "转":
            task = "设置悬念"
        elif emotion == "合":
            task = "情感释放"
        else:
            task = random.choice(cls._TASK_TYPES)

        # 读者状态
        if dilemma <= 2:
            reader_state = cls._READER_STATES.get(min(dilemma, 5), cls._READER_STATES[1])
        else:
            reader_state = cls._READER_STATES.get(min(dilemma, 5), cls._READER_STATES[3])

        # 视角
        perspective = cls._PERSPECTIVES[chapter_number % len(cls._PERSPECTIVES)]

        # 场景拆解
        scene_count = entry.scene_count if entry else 3
        scenes = cls._breakdown_scenes(dom_type, scene_count, word_target)

        plan = ChapterPlan(
            chapter_number=chapter_number,
            outline_id=outline.outline_id,
            dilemma_level=dilemma,
            technique=technique,
            technique_d=d,
            task_type=task,
            reader_state=reader_state,
            perspective=perspective,
            scenes=scenes,
            word_target=word_target,
        )

        return plan

    @classmethod
    def _breakdown_scenes(cls, dominant_type: str,
                          scene_count: int,
                          word_target: int) -> list[ScenePlan]:
        """拆解场景分配字数。第一个场景占60%篇幅（关键场景）。"""
        templates = cls._SCENE_TEMPLATES.get(dominant_type, cls._SCENE_TEMPLATES["均衡型"])
        scenes = []

        # 确保模板够用
        selected = []
        for i in range(scene_count):
            selected.append(templates[i % len(templates)])

        # 字数分配：第1个占60%，其余平均
        if scene_count >= 1:
            key_words = int(word_target * 0.6)
            rest_words = word_target - key_words
            other_words = rest_words // max(scene_count - 1, 1)

            for i in range(scene_count):
                is_key = (i == 0)
                desc = selected[i] if i < len(selected) else templates[i % len(templates)]
                ws = key_words if is_key else other_words
                scenes.append(ScenePlan(
                    order=i + 1,
                    description=desc,
                    characters="",
                    emotion="紧张" if is_key else "缓和",
                    word_target=ws,
                    is_key_scene=is_key,
                ))

        return scenes
