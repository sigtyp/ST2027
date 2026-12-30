"""Greedy alignment of MDF records and field lines by normalized value."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Sequence, Tuple

from st2027.stage2.mdf_parser import FieldLine, MdfRecord, normalize_field_value
from st2027.stage2.mdf_similarity import value_similarity

# Marker pairs that count as the same field: gloss vs definition in the
# English (ge/de), national (gn/dn) and regional (gr/dr) language.
_MARKER_EQUIVALENCE: dict[str, frozenset[str]] = {
    "gn": frozenset({"gn", "dn"}),
    "dn": frozenset({"gn", "dn"}),
    "de": frozenset({"de", "ge"}),
    "ge": frozenset({"de", "ge"}),
    "gr": frozenset({"gr", "dr"}),
    "dr": frozenset({"gr", "dr"}),
}


def markers_equivalent(gold: str, pred: str) -> bool:
    """Return whether two marker codes belong to the same substitution group."""
    if gold == pred:
        return True
    gold_group = _MARKER_EQUIVALENCE.get(gold, frozenset({gold}))
    pred_group = _MARKER_EQUIVALENCE.get(pred, frozenset({pred}))
    return bool(gold_group & pred_group)


@dataclass(frozen=True)
class RecordMatch:
    """One aligned gold/pred record pair."""

    gold_index: int
    pred_index: int
    similarity: float


@dataclass(frozen=True)
class LineMatch:
    """One aligned gold/pred field line inside a record pair."""

    gold_index: int
    pred_index: int
    similarity: float


@dataclass(frozen=True)
class RecordAlignmentResult:
    """Record-level greedy alignment output."""

    matched: List[RecordMatch]
    missing_gold: List[int]
    extra_pred: List[int]


@dataclass(frozen=True)
class LineAlignmentResult:
    """Line-level greedy alignment output within one record."""

    matched: List[LineMatch]
    missing_gold: List[int]
    extra_pred: List[int]


def _greedy_match(
    candidates: List[Tuple[float, int, int]],
    n_gold: int,
    n_pred: int,
    tie_break: Callable[[int, int], int] | None = None,
) -> Tuple[List[Tuple[int, int, float]], List[int], List[int]]:
    """Pair best-similarity candidates first; ``tie_break`` orders equal similarities."""
    candidates.sort(
        key=lambda item: (
            -item[0],
            tie_break(item[1], item[2]) if tie_break else 0,
            item[1],
            item[2],
        )
    )
    used_gold: set[int] = set()
    used_pred: set[int] = set()
    matched: List[Tuple[int, int, float]] = []

    for sim, gold_idx, pred_idx in candidates:
        if gold_idx in used_gold or pred_idx in used_pred:
            continue
        used_gold.add(gold_idx)
        used_pred.add(pred_idx)
        matched.append((gold_idx, pred_idx, sim))

    missing_gold = [idx for idx in range(n_gold) if idx not in used_gold]
    extra_pred = [idx for idx in range(n_pred) if idx not in used_pred]
    return matched, missing_gold, extra_pred


def align_records(
    gold: Sequence[MdfRecord],
    pred: Sequence[MdfRecord],
    *,
    threshold: float = 0.6,
) -> RecordAlignmentResult:
    """Greedy one-to-one record matching by value fingerprint.

    Similarity is the higher of the written-order and the sorted fingerprint
    ratios. The sorted one pairs entries whose fields are written in another
    order; the written-order one keeps pairing entries whose fields are
    segmented differently (one field holding a list the gold splits into
    several), where sorting scatters the text.
    """
    gold_fps = [(r.fingerprint(), r.sorted_fingerprint()) for r in gold]
    pred_fps = [(r.fingerprint(), r.sorted_fingerprint()) for r in pred]
    candidates: List[Tuple[float, int, int]] = []
    for gold_idx, (gold_fp, gold_sorted) in enumerate(gold_fps):
        for pred_idx, (pred_fp, pred_sorted) in enumerate(pred_fps):
            sim = max(
                value_similarity(gold_fp, pred_fp),
                value_similarity(gold_sorted, pred_sorted),
            )
            if sim >= threshold:
                candidates.append((sim, gold_idx, pred_idx))

    matched_raw, missing_gold, extra_pred = _greedy_match(candidates, len(gold), len(pred))
    matched = [
        RecordMatch(gold_index=gi, pred_index=pi, similarity=sim)
        for gi, pi, sim in matched_raw
    ]
    return RecordAlignmentResult(
        matched=matched,
        missing_gold=missing_gold,
        extra_pred=extra_pred,
    )


def align_lines(
    gold_lines: Sequence[FieldLine],
    pred_lines: Sequence[FieldLine],
    *,
    threshold: float = 0.7,
) -> LineAlignmentResult:
    """Greedy line alignment by normalized value within a record pair.

    When several pairs are equally similar (identical values such as ``\\hm 2``
    and ``\\sn 2``), pairs whose markers match are taken first, so reordered
    fields keep their markers instead of being paired by position.
    """
    candidates: List[Tuple[float, int, int]] = []
    for gold_idx, gold_line in enumerate(gold_lines):
        gold_value = normalize_field_value(gold_line.value)
        for pred_idx, pred_line in enumerate(pred_lines):
            sim = value_similarity(gold_value, normalize_field_value(pred_line.value))
            if sim >= threshold:
                candidates.append((sim, gold_idx, pred_idx))

    def marker_mismatch(gold_idx: int, pred_idx: int) -> int:
        return 0 if markers_equivalent(gold_lines[gold_idx].marker, pred_lines[pred_idx].marker) else 1

    matched_raw, missing_gold, extra_pred = _greedy_match(
        candidates, len(gold_lines), len(pred_lines), tie_break=marker_mismatch
    )
    matched = [
        LineMatch(gold_index=gi, pred_index=pi, similarity=sim)
        for gi, pi, sim in matched_raw
    ]
    return LineAlignmentResult(
        matched=matched,
        missing_gold=missing_gold,
        extra_pred=extra_pred,
    )
