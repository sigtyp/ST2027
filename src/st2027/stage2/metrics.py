"""Metric dataclasses for Stage 2 MDF evaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from st2027.stage1.metrics import CharacterQualityMetrics


@dataclass
class PrfCounts:
    """Micro precision/recall/F1 counts."""

    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        denom = self.tp + self.fp
        return self.tp / denom if denom else 0.0

    @property
    def recall(self) -> float:
        denom = self.tp + self.fn
        return self.tp / denom if denom else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0


@dataclass
class ReadOrderMetrics:
    """OmniDocBench-style read order over gold and predicted records."""

    read_order_edit: float = 0.0
    edit_distance: int = 0
    max_length: int = 0


@dataclass
class MdfPageMetrics:
    """Evaluation output for one gold/pred MDF page pair."""

    n_gold_records: int = 0
    n_pred_records: int = 0
    record: PrfCounts = field(default_factory=PrfCounts)
    marker: PrfCounts = field(default_factory=PrfCounts)
    read_order: ReadOrderMetrics = field(default_factory=ReadOrderMetrics)
    field_value_quality: CharacterQualityMetrics = field(
        default_factory=CharacterQualityMetrics
    )
    headword_quality: CharacterQualityMetrics = field(
        default_factory=CharacterQualityMetrics
    )
    gloss_quality: CharacterQualityMetrics = field(
        default_factory=CharacterQualityMetrics
    )
    # gold marker -> predicted marker -> count, for aligned lines whose markers differ.
    marker_confusion: Dict[str, Dict[str, int]] = field(default_factory=dict)
    missing_headwords: List[str] = field(default_factory=list)
    extra_headwords: List[str] = field(default_factory=list)

    @property
    def entry_f1(self) -> float:
        """F1 over matched, extra, and missing dictionary entries."""
        return self.record.f1

    @property
    def mdf_fields_f1(self) -> float:
        """F1 over MDF field-line marker assignment across all records."""
        return self.marker.f1
