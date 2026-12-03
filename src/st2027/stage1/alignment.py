"""
Stage 1 flat alignment: OmniDocBench quick_match (line-level), then a merge of
neighbouring units whose line breaks differ (``reflow.py``).

Each flat line is one alignment unit. quick_match merges adjacent pred lines
when a gold line was split across multiple OCR lines (Adjacency Search Match).
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

from rapidfuzz import fuzz

from st2027.order import OrderMetrics, order_breaks
from st2027.stage1.quick_match import grapheme_ned, quick_match_lines
from st2027.stage1.reflow import merge_neighbouring_units
from st2027.stage1.tag_parser import (
    casefold_letters_for_eval,
    normalize_line_text,
    strip_tags,
)

Row = Dict[str, str]


@dataclass(frozen=True)
class RowSpan:
    """One or more flat lines treated as one alignment unit.

    ``indices`` are the line positions in the unit, in file order. They need not
    be adjacent, so ``start_index``/``end_index`` do not imply the lines between.
    """

    span_id: str
    rows: List[Row]
    indices: List[int]
    start_index: int
    end_index: int
    text: str
    tagged_text: str

    @property
    def row_count(self) -> int:
        return len(self.indices)


@dataclass(frozen=True)
class AlignedSpanPair:
    """One matched or unmatched alignment unit."""

    pred: Optional[RowSpan]
    gold: Optional[RowSpan]
    similarity: float
    text_edit: float


@dataclass(frozen=True)
class AlignmentResult:
    """Alignment output shared by Stage 1 character and typography metrics."""

    pairs: List[AlignedSpanPair]
    pred_rows: List[Row]
    gold_rows: List[Row]

    @property
    def matched_count(self) -> int:
        return sum(1 for pair in self.pairs if pair.pred and pair.gold)

    @property
    def missing_count(self) -> int:
        return sum(1 for pair in self.pairs if pair.gold and not pair.pred)

    @property
    def extra_count(self) -> int:
        return sum(1 for pair in self.pairs if pair.pred and not pair.gold)


def clean_text(text: str) -> str:
    """Tag-strip and normalize text for semantic matching and text metrics."""
    return normalize_line_text(strip_tags(text))


def _span_text(rows: List[Row], *, tagged: bool) -> str:
    parts = [r.get("text", "") if tagged else clean_text(r.get("text", "")) for r in rows]
    joined = " ".join(p for p in parts if p)
    return normalize_line_text(joined) if not tagged else joined


def _rows_for_indices(rows: List[Row], indices: List[int]) -> List[Row]:
    return [rows[i] for i in indices]


def _make_span(
    rows: List[Row],
    indices: List[int],
    *,
    prefix: str,
    tagged: bool,
) -> RowSpan:
    selected = _rows_for_indices(rows, indices)
    start = indices[0]
    end = indices[-1]
    return RowSpan(
        span_id=f"{prefix}{start}_{end}",
        rows=selected,
        indices=list(indices),
        start_index=start,
        end_index=end,
        text=_span_text(selected, tagged=False),
        tagged_text=_span_text(selected, tagged=True),
    )


def _quick_match_to_pairs(
    pred_rows: List[Row],
    gold_rows: List[Row],
    raw_matches: List[Dict[str, object]],
) -> List[AlignedSpanPair]:
    pairs: List[AlignedSpanPair] = []
    for idx, match in enumerate(raw_matches):
        gold_indices: List[int] = match["gold_indices"]  # type: ignore[assignment]
        pred_indices: List[int] = match["pred_indices"]  # type: ignore[assignment]
        text_edit = float(match["edit"])  # type: ignore[arg-type]

        gold_span = (
            _make_span(gold_rows, gold_indices, prefix=f"g{idx}_", tagged=True)
            if gold_indices
            else None
        )
        pred_span = (
            _make_span(pred_rows, pred_indices, prefix=f"p{idx}_", tagged=True)
            if pred_indices
            else None
        )
        pairs.append(
            AlignedSpanPair(
                pred=pred_span,
                gold=gold_span,
                similarity=max(0.0, 1.0 - text_edit),
                text_edit=text_edit,
            )
        )

    pairs.sort(
        key=lambda pair: (
            pair.pred.start_index if pair.pred else float("inf"),
            pair.gold.start_index if pair.gold else float("inf"),
        )
    )
    return pairs


def align_lines_quick_match(
    pred_rows: List[Row],
    gold_rows: List[Row],
) -> AlignmentResult:
    """Align flat lines with quick_match, then merge reflowed neighbours."""
    norm_gold = [clean_text(r.get("text", "")) for r in gold_rows]
    norm_pred = [clean_text(r.get("text", "")) for r in pred_rows]
    gold_tagged = [r.get("text", "") for r in gold_rows]
    pred_tagged = [r.get("text", "") for r in pred_rows]

    raw = quick_match_lines(norm_gold, norm_pred, gold_tagged, pred_tagged)
    raw = merge_neighbouring_units(raw, norm_gold, norm_pred)
    pairs = _quick_match_to_pairs(pred_rows, gold_rows, raw)
    return AlignmentResult(pairs=pairs, pred_rows=pred_rows, gold_rows=gold_rows)


def _single_unit(
    pred_rows: List[Row],
    gold_rows: List[Row],
    pred_order: List[int],
) -> AlignmentResult:
    gold_span = _make_span(gold_rows, list(range(len(gold_rows))), prefix="g", tagged=True)
    pred_span = _make_span(pred_rows, pred_order, prefix="p", tagged=True)
    ned = grapheme_ned(pred_span.text, gold_span.text)
    pair = AlignedSpanPair(pred=pred_span, gold=gold_span, similarity=1.0 - ned, text_edit=ned)
    return AlignmentResult(pairs=[pair], pred_rows=pred_rows, gold_rows=gold_rows)


# A predicted line is placed in the gold text only if this share of it matches
# (rapidfuzz partial ratio, 0-100) and it is long enough not to match anywhere.
_PLACE_MIN_SCORE = 60.0
_PLACE_MIN_CHARS = 5
# A nearer occurrence scoring at most this much below the best one is preferred.
_PLACE_TIE_SCORE = 5.0

# Sortable key ``(gold offset, predicted index)`` per predicted line, and the
# gold character span it was placed at (None if it was not placed).
Placements = tuple[List[tuple[int, int]], List[Optional[tuple[int, int]]]]
_LEFTMOST_MAX_STEPS = 20


def _leftmost_match(text: str, gold_text: str, start: int, end: int, min_score: float) -> int | None:
    """Start of the leftmost match of ``text`` in ``gold_text[start:end]`` scoring ≥ ``min_score``.

    rapidfuzz returns one best-scoring occurrence, not necessarily the first;
    re-search before the end of each occurrence found (the window always
    shrinks; at most ``_LEFTMOST_MAX_STEPS`` searches).
    """
    found = None
    for _ in range(_LEFTMOST_MAX_STEPS):
        if end <= start:
            break
        match = fuzz.partial_ratio_alignment(text, gold_text[start:end])
        if match is None or match.score < min_score:
            break
        found = start + match.dest_start
        end = min(end - 1, found + len(text) - 1)
    return found


def gold_placements(line_alignment: AlignmentResult, *, local_first: bool = True) -> Placements:
    """Where each predicted line occurs in the gold text.

    Returns a sortable key ``(gold character offset, predicted index)`` and
    the gold span the line was placed at (None if not placed on its own) per
    predicted line. The line's best
    match score over the whole gold text is found first; with ``local_first``,
    the line then goes to the nearest following occurrence (searching growing
    windows from the previous placed line) that scores within
    ``_PLACE_TIE_SCORE`` of that best, so text that occurs several times on the
    page keeps the reading order. A line that is too short or matches too
    weakly is not placed and keeps the position of the line before it, so it
    stays next to its predicted neighbour.
    """
    gold_text = casefold_letters_for_eval(_span_text(line_alignment.gold_rows, tagged=False))
    keys: List[tuple[int, int]] = []
    spans: List[Optional[tuple[int, int]]] = []
    last, last_end = -1, 0
    for i, row in enumerate(line_alignment.pred_rows):
        text = casefold_letters_for_eval(clean_text(row.get("text", "")))
        span = None
        if len(text) >= _PLACE_MIN_CHARS:
            best = fuzz.partial_ratio_alignment(text, gold_text)
            if best is not None and best.score >= _PLACE_MIN_SCORE:
                position = best.dest_start
                if last >= 0 and local_first:
                    size = last_end - last + 2 * len(text) + 20
                    while True:
                        near = _leftmost_match(
                            text, gold_text, last, last + size, best.score - _PLACE_TIE_SCORE
                        )
                        if near is not None:
                            position = near
                            break
                        if last + size >= len(gold_text):
                            break
                        size *= 2
                last, last_end = position, min(position + len(text), len(gold_text))
                span = (last, last_end)
        keys.append((last, i))
        spans.append(span)
    return keys, spans


def reading_order(placements: Placements, gold_rows: Sequence[Dict[str, Any]]) -> OrderMetrics:
    """ReadOrderError (1 - edge accuracy) from the gold positions of the placed lines.

    See ``st2027.order``. A placed line counts only if it covers gold
    characters that no earlier line covered, so text that repeats covered gold
    adds no steps, and a line split into pieces gives consecutive positions.
    Jumps are divided by the number of locatable gold lines (at least
    ``_PLACE_MIN_CHARS`` characters) minus one, not by predicted lines, so
    splitting, repeating or padding lines cannot dilute the error. With fewer
    than two locatable gold lines no order can be observed and the error is 0.
    """
    n = sum(
        1
        for row in gold_rows
        if len(casefold_letters_for_eval(clean_text(row.get("text", "")))) >= _PLACE_MIN_CHARS
    )
    if n < 2:
        return OrderMetrics()
    keys, spans = placements
    covered = bytearray(max((s[1] for s in spans if s), default=0))
    positions: List[tuple[int, int]] = []
    for key, span in zip(keys, spans):
        if span is None:
            continue
        start, end = span
        if covered[start:end].count(0):
            covered[start:end] = b"\x01" * (end - start)
            positions.append(key)
    if not positions:
        return OrderMetrics(breaks=1, steps=1)
    return OrderMetrics(breaks=order_breaks(positions, n).breaks, steps=n - 1)


def page_alignments(
    line_alignment: AlignmentResult, placements: Sequence[Placements]
) -> List[tuple[str, AlignmentResult]]:
    """Whole-page alternatives to the line alignment, for the content metrics.

    * ``page``: all predicted text against all gold text, in predicted order.
      Insensitive to where lines break.
    * ``page_reordered``: the same, with predicted lines sorted by where they
      occur in the gold text (one candidate per placement strategy).
      Insensitive to moved blocks such as a swapped column, also when the lines
      are wrapped differently.

    Each is a valid alignment of the predicted text to the gold text, so its
    edit count is an upper bound of the true content error, like the line
    alignment's.
    """
    pred_rows, gold_rows = line_alignment.pred_rows, line_alignment.gold_rows
    if not pred_rows or not gold_rows:
        return []
    pred_order = list(range(len(pred_rows)))
    alternatives = [("page", _single_unit(pred_rows, gold_rows, pred_order))]
    seen = [pred_order]
    for keys, _ in placements:
        reordered = [i for _, i in sorted(keys)]
        if reordered not in seen:
            seen.append(reordered)
            alternatives.append(("page_reordered", _single_unit(pred_rows, gold_rows, reordered)))
    return alternatives
