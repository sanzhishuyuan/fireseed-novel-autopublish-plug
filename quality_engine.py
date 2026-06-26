"""
FireSeed Novel Plugin — Conflict Quality Engine (v4.1)

核心冲突质量公式:
   冲突质量 = 困境强度 × (wA·A + wB·B + wC·C) / D

低困境作品替代指标:
   化解效率 = 困境强度 × (A+B+C) / 化解总字数(千字)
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
