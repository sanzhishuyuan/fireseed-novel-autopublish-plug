"""
FireSeed Novel Plugin — Conflict Quality Engine (v4.1)

核心冲突质量公式:
   冲突质量 = 困境强度 × (wA·A + wB·B + wC·C) / D

低困境作品替代指标:
   化解效率 = 困境强度 × (A+B+C) / 化解总字数(千字)

内容去重检测 (v4.2 新增):
   跨章重复 ≥ 30% 警告 / ≥ 70% 拒绝
   章内重复 ≥ 40% 警告 / ≥ 60% 拒绝
"""

from collections import deque

# ── Import config (compatible with standalone and plugin modes) ──
try:
    from . import config as _cfg
except ImportError:
    import config as _cfg


class QualityReport:
    """Per-chapter conflict quality report."""

    def __init__(self):
        self.dilemma_level: int = 0
        self.score_A: float = 0.0
        self.score_B: float = 0.0
        self.score_C: float = 0.0
        self.technique: str = ""
        self.technique_repeat_d: int = 1
        self.weights: dict = None
        self.conflict_quality: float = 0.0
        self.resolve_words: int = 0
        self.resolve_efficiency: float = 0.0
        self.passed: bool = False
        self.pass_threshold: float = 0.0

    @property
    def weighted_sum(self) -> float:
        w = self.weights or {"wA": 1.0, "wB": 1.0, "wC": 1.0}
        return w["wA"] * self.score_A + w["wB"] * self.score_B + w["wC"] * self.score_C

    def compute(self) -> "QualityReport":
        """Compute conflict quality and pass/fail."""
        w = self.weights or _cfg.CONFLICT_WEIGHTS.get("其他", {"wA": 1.0, "wB": 1.0, "wC": 1.0})
        self.weights = w

        ws = w["wA"] * self.score_A + w["wB"] * self.score_B + w["wC"] * self.score_C
        self.conflict_quality = self.dilemma_level * ws / max(self.technique_repeat_d, 1)

        threshold_ratio = _cfg.CONFLICT_PASS_THRESHOLD.get(self.dilemma_level, 0.5)
        self.pass_threshold = self.dilemma_level * threshold_ratio
        self.passed = self.conflict_quality >= self.pass_threshold

        # Low-dilemma: resolve efficiency
        if self.dilemma_level <= 2 and self.resolve_words > 0:
            self.resolve_efficiency = (
                self.dilemma_level * (self.score_A + self.score_B + self.score_C)
                / (self.resolve_words / 1000)
            )
            if not self.passed:
                self.passed = self.resolve_efficiency >= 1.0

        return self

    def summary(self) -> str:
        check = "通过" if self.passed else "不通过"
        return (
            f"冲突质量报告:\n"
            f"   困境等级: {self.dilemma_level}/5\n"
            f"   三要素 A={self.score_A:.1f} B={self.score_B:.1f} C={self.score_C:.1f}\n"
            f"   权重 wA={self.weights['wA']:.1f} wB={self.weights['wB']:.1f} wC={self.weights['wC']:.1f}\n"
            f"   技巧重复度 D={self.technique_repeat_d}\n"
            f"   冲突质量: {self.conflict_quality:.2f} (阈值 {self.pass_threshold:.2f})\n"
            f"   [{check}]"
        )


class TechniqueTracker:
    """滑动窗口跟踪最近3章使用的技巧，用于计算D值。"""

    def __init__(self, window_size: int = 3):
        self._window: deque = deque(maxlen=window_size)

    def push(self, technique: str):
        self._window.append(technique)

    def count_recent(self, technique: str) -> int:
        return sum(1 for t in self._window if t == technique)

    def compute_d(self, technique: str) -> int:
        return self.count_recent(technique) + 1

    def get_recent(self) -> list:
        return list(self._window)


# ═══════════════════════════════════════════════════════
#  Content Dedup (v4.2) — 内容去重检测
# ═══════════════════════════════════════════════════════


class ContentDedupReport:
    """内容去重检测报告"""

    def __init__(self):
        self.passed: bool = True
        self.cross_chapter_ratio: float = 0.0    # 跨章重复比例
        self.intra_chapter_ratio: float = 0.0    # 章内重复比例
        self.match_count: int = 0                 # 匹配段落数
        self.total_paragraphs: int = 0            # 总段落数
        self.warnings: list[str] = []             # 警告列表
        self.repeated_paragraphs: list[tuple[int, str]] = []  # (段落号, 签名)

    def summary(self) -> str:
        """格式化的摘要输出"""
        if self.passed and not self.warnings:
            return (
                f"内容去重检测:\n"
                f"   段落数: {self.total_paragraphs}\n"
                f"   跨章重复: {self.cross_chapter_ratio:.0%}\n"
                f"   章内重复: {self.intra_chapter_ratio:.0%}\n"
                f"   [通过]"
            )
        lines = [
            "内容去重检测:",
            f"   段落数: {self.total_paragraphs}",
            f"   跨章重复: {self.cross_chapter_ratio:.0%}",
            f"   章内重复: {self.intra_chapter_ratio:.0%}",
        ]
        for w in self.warnings:
            lines.append(f"   ⚠️ {w}")
        if not self.passed:
            lines.append("   [❌ 不通过 — 建议重新创作]")
        return "\n".join(lines)


class ContentDedupChecker:
    """
    内容去重检测器 v4.2

    原理：
      按段落分割新内容，用段落首 N 字做签名，
      与历史发布内容进行比对，检测跨章和章内重复。

    阈值（可调，见 config.py）：
      - cross_chapter ≥ 30% 警告 / ≥ 70% 拒绝
      - intra_chapter  ≥ 40% 警告 / ≥ 60% 拒绝
    """

    def __init__(self):
        # 小说级历史段落签名队列，keyed by novel_id
        self._history: dict[str, list[str]] = {}

    def _ensure_history(self, novel_id: str) -> list[str]:
        if novel_id not in self._history:
            self._history[novel_id] = []
        return self._history[novel_id]

    def _split_paragraphs(self, text: str) -> list[str]:
        """按换行符分割为段落，过滤空段落和过短的段落。"""
        raw = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        return [p.strip() for p in raw if len(p.strip()) > 10]

    def _signature(self, paragraph: str) -> str:
        """取段落前 N 字的去空白签名。"""
        clean = paragraph.strip()
        n = getattr(_cfg, "DEDUP_SIGNATURE_LEN", 15)
        return clean[:n]

    def feed(self, novel_id: str, content: str):
        """记录已发布的章节内容，供后续章节去重比对。"""
        history = self._ensure_history(novel_id)
        paragraphs = self._split_paragraphs(content)
        sigs = [self._signature(p) for p in paragraphs]
        window = getattr(_cfg, "DEDUP_HISTORY_WINDOW", 100)
        history.extend(sigs)
        if len(history) > window:
            self._history[novel_id] = history[-window:]

    def check(self, novel_id: str, content: str, chapter_title: str = "") -> ContentDedupReport:
        """
        检测新内容的重复程度。

        返回 ContentDedupReport 包含：
          - cross_chapter_ratio: 跨章重复比例
          - intra_chapter_ratio: 章内重复比例
          - passed: 是否通过检测
          - warnings: 具体警告
        """
        report = ContentDedupReport()
        paragraphs = self._split_paragraphs(content)
        report.total_paragraphs = len(paragraphs)

        if not paragraphs:
            report.warnings.append("内容为空或段落不足")
            return report

        sigs = [self._signature(p) for p in paragraphs]

        # ── Cross-chapter dedup ──
        history = self._ensure_history(novel_id)
        if history:
            cross_matches = sum(1 for s in sigs if s in history)
            report.cross_chapter_ratio = cross_matches / len(sigs)
            report.match_count = cross_matches
            if cross_matches > 0:
                report.repeated_paragraphs = [
                    (i, s) for i, s in enumerate(sigs) if s in history
                ]

        # ── Intra-chapter dedup ──
        seen: set[str] = set()
        intra_dup = 0
        for s in sigs:
            if s in seen:
                intra_dup += 1
            else:
                seen.add(s)
        report.intra_chapter_ratio = intra_dup / len(sigs) if sigs else 0

        # ── Evaluate thresholds ──
        cross_warn = getattr(_cfg, "DEDUP_CROSS_CHAPTER_WARN", 0.30)
        cross_reject = getattr(_cfg, "DEDUP_CROSS_CHAPTER_REJECT", 0.70)
        intra_warn = getattr(_cfg, "DEDUP_INTRA_CHAPTER_WARN", 0.40)
        intra_reject = getattr(_cfg, "DEDUP_INTRA_CHAPTER_REJECT", 0.60)

        # Cross-chapter warnings
        if report.cross_chapter_ratio >= cross_reject:
            report.passed = False
            report.warnings.append(
                f"跨章重复 {report.cross_chapter_ratio:.0%} ≥ {cross_reject:.0%}，请重新创作"
            )
        elif report.cross_chapter_ratio >= cross_warn:
            report.warnings.append(
                f"跨章重复 {report.cross_chapter_ratio:.0%} ≥ {cross_warn:.0%}，建议增加独有内容"
            )

        # Intra-chapter warnings
        if report.intra_chapter_ratio >= intra_reject:
            report.passed = False
            report.warnings.append(
                f"章内重复 {report.intra_chapter_ratio:.0%} ≥ {intra_reject:.0%}，避免段落在同章内多次出现"
            )
        elif report.intra_chapter_ratio >= intra_warn:
            report.warnings.append(
                f"章内重复 {report.intra_chapter_ratio:.0%} ≥ {intra_warn:.0%}，建议精简重复段落"
            )

        return report


# ═══════════════════════════════════════════════════════
#  Original QualityEngine (unchanged below)
# ═══════════════════════════════════════════════════════


class QualityEngine:
    """Manages conflict quality evaluation across chapters."""

    def __init__(self, novel_type: str = "其他"):
        self.novel_type = novel_type if novel_type in _cfg.CONFLICT_WEIGHTS else "其他"
        self.weights = _cfg.CONFLICT_WEIGHTS[self.novel_type]
        self.technique_tracker = TechniqueTracker(window_size=3)

    def evaluate(
        self,
        dilemma_level: int,
        score_a: float,
        score_b: float,
        score_c: float,
        technique: str,
        resolve_words: int = 0,
        quality_override_d: int | None = None,
    ) -> QualityReport:
        """Evaluate a chapter's conflict quality."""
        report = QualityReport()
        report.dilemma_level = max(1, min(5, dilemma_level))
        report.score_A = max(0, min(3, score_a))
        report.score_B = max(0, min(3, score_b))
        report.score_C = max(0, min(3, score_c))
        report.technique = technique
        report.resolve_words = resolve_words

        if quality_override_d is not None:
            report.technique_repeat_d = quality_override_d
        else:
            report.technique_repeat_d = self.technique_tracker.compute_d(technique)

        report.weights = self.weights
        report.compute()

        self.technique_tracker.push(technique)
        return report


# ══════════════════════════════════════════════════
# FullValidator — 全链路审校 (v4.3)
# ══════════════════════════════════════════════════


class FullValidationReport:
    """全链路校验报告。"""

    def __init__(self):
        self.passed: bool = True
        self.checks: dict = {}       # check_name → bool
        self.warnings: list = []     # list[str]

    def add_check(self, name: str, passed: bool, detail: str = ""):
        self.checks[name] = passed
        if not passed:
            self.passed = False
            self.warnings.append(detail)

    def summary(self) -> str:
        lines = ["📋 全链路审校报告:"]
        for name, passed in self.checks.items():
            icon = "✅" if passed else "❌"
            lines.append(f"  {icon} {name}")
        if not self.passed:
            lines.append("")
            for w in self.warnings:
                lines.append(f"  ⚠️ {w}")
        lines.append(f"  {'✅ 全部通过' if self.passed else '❌ 存在不通过项'}")
        return "\n".join(lines)


class FullValidator:
    """
    全链路内容审校器。
    校验项目: AI指纹词 / 禁用句式 / 句长规则 / 首段规则 / 尾段规则 / 元认知5关清单
    """

    @staticmethod
    def _scan_ai_fingerprints(text: str) -> list[str]:
        """扫描AI指纹词。"""
        findings = []
        for word, replacement in _cfg.AI_FINGERPRINT_REPLACEMENTS.items():
            if word in text:
                rep = f"建议替换为「{replacement}」" if replacement else "建议删除"
                findings.append(f"发现AI指纹词「{word}」，{rep}")
        for phrase in _cfg.FORBIDDEN_PHRASES:
            if phrase in text:
                findings.append(f"发现禁用句式「{phrase}」")
        return findings

    @staticmethod
    def _scan_sentence_length(text: str) -> list[str]:
        """扫描超过SENTENCE_MAX_LEN字的句子。"""
        findings = []
        # 按句号、问号、感叹号、分号拆分句子
        import re
        sentences = re.split(r'[。！？；]', text)
        for i, sent in enumerate(sentences):
            stripped = sent.strip()
            if len(stripped) > _cfg.SENTENCE_MAX_LEN:
                findings.append(
                    f"第{i + 1}句过长({len(stripped)}字 > {_cfg.SENTENCE_MAX_LEN}字)"
                )
        return findings

    @staticmethod
    def _check_first_paragraph(text: str) -> list[str]:
        """检查首段是否符合规则。"""
        findings = []
        paragraphs = text.strip().split("\n\n")
        if not paragraphs:
            findings.append("首段为空")
            return findings

        first = paragraphs[0].strip()
        # 检查是否以禁用开头
        for forbid in _cfg.FIRST_PARAGRAPH_FORBIDDEN:
            if forbid in first:
                findings.append(f"首段包含禁用开头「{forbid}」")
                break

        # 检查是否过短（可能是介绍性内容）
        if len(first) < 20:
            findings.append(f"首段过短({len(first)}字)，可能缺乏抓力")

        return findings

    @staticmethod
    def _check_last_paragraph(text: str) -> list[str]:
        """检查尾段是否符合规则。"""
        findings = []
        paragraphs = text.strip().split("\n\n")
        if len(paragraphs) < 2:
            findings.append("内容段落不足，无法检查尾段")
            return findings

        last = paragraphs[-1].strip()
        # 检查是否以禁用结尾
        for forbid in _cfg.LAST_PARAGRAPH_FORBIDDEN:
            if forbid in last:
                findings.append(f"尾段包含禁用结语「{forbid}」")
                break

        # 检查是否过短或过长
        if len(last) < 10:
            findings.append(f"尾段过短({len(last)}字)，可能过于仓促")
        elif len(last) > _cfg.SENTENCE_MAX_LEN * 3:
            findings.append(f"尾段过长({len(last)}字)，建议精简")

        return findings

    @staticmethod
    def generate_metacognitive_checklist(text: str) -> str:
        """生成元认知5关自检清单（不自检，只生成清单供Agent执行）。"""
        lines = ["【元认知自检 5 关】"]
        lines.append("")

        # 关卡1: 删减测试
        lines.append("关卡1 — 删减测试")
        lines.append("删除本章最后一段，内容是否受损？不受损则删除该段。")
        lines.append("")

        # 关卡2: 替换测试
        lines.append("关卡2 — 替换测试")
        lines.append("是否有超过20字的表述可以用更短方式说清楚？有则替换。")
        lines.append("")

        # 关卡3: 出声测试
        lines.append("关卡3 — 出声测试")
        lines.append("通读本章，是否有句子读起来像念稿子？有则修改。")

        # 检查句长
        sentence_warnings = FullValidator._scan_sentence_length(text)
        if sentence_warnings:
            lines.append(f"  ⚠️ 检测到 {len(sentence_warnings)} 句超长句子，请优先检查这些句子：")
            for w in sentence_warnings[:3]:
                lines.append(f"     • {w}")
        lines.append("")

        # 关卡4: So what 测试
        lines.append("关卡4 — So what 测试")
        lines.append("任选一段，读者读完会想「所以呢」吗？会则补充信息或删除。")
        lines.append("")

        # 关卡5: AI味检测
        lines.append("关卡5 — AI味检测")
        lines.append("全文检索 AI 指纹词和禁用句式。")
        ai_findings = FullValidator._scan_ai_fingerprints(text)
        if ai_findings:
            lines.append(f"  ⚠️ 检测到 {len(ai_findings)} 处 AI 指纹特征，务必处理：")
            for w in ai_findings:
                lines.append(f"     • {w}")
        else:
            lines.append("  ✅ 未检测到 AI 指纹词")
        lines.append("")
        lines.append("通关标准：5关全部通关 → 可发布。任一不通关 → 修改后重新校验。")

        return "\n".join(lines)

    @classmethod
    def validate(cls, text: str) -> FullValidationReport:
        """
        执行全链路校验。

        Args:
            text: 章节正文内容

        Returns:
            FullValidationReport 校验报告
        """
        report = FullValidationReport()

        # 1. AI指纹词扫描
        ai_findings = cls._scan_ai_fingerprints(text)
        report.add_check(
            "AI指纹词检测",
            passed=len(ai_findings) == 0,
            detail="\n".join(ai_findings) if ai_findings else "",
        )

        # 2. 句长检测
        sentence_findings = cls._scan_sentence_length(text)
        report.add_check(
            "句长规则检测",
            passed=len(sentence_findings) == 0,
            detail="\n".join(sentence_findings) if sentence_findings else "",
        )

        # 3. 首段检测
        first_findings = cls._check_first_paragraph(text)
        report.add_check(
            "首段规则检测",
            passed=len(first_findings) == 0,
            detail="\n".join(first_findings) if first_findings else "",
        )

        # 4. 尾段检测
        last_findings = cls._check_last_paragraph(text)
        report.add_check(
            "尾段规则检测",
            passed=len(last_findings) == 0,
            detail="\n".join(last_findings) if last_findings else "",
        )

        # 5. 字数检测（最低要求）
        stripped = text.strip()
        word_count = len(stripped.replace("\n", "").replace(" ", "").replace("\r", ""))
        report.add_check(
            f"字数检测（{word_count}字 ≥ {_cfg.MIN_CHAPTER_WORDS}字）",
            passed=word_count >= _cfg.MIN_CHAPTER_WORDS,
            detail=f"当前{word_count}字，需至少{_cfg.MIN_CHAPTER_WORDS}字",
        )

        return report
