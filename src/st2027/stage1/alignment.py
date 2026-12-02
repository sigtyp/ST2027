"""
Stage 1 flat alignment: OmniDocBench quick_match (line-level), then a merge of
neighbouring units whose line breaks differ (``reflow.py``).

Each flat line is one alignment unit. quick_match merges adjacent pred lines
when a gold line was split across multiple OCR lines (Adjacency Search Match).
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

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


def _gold_positions(
    pred_texts: List[str], gold_text: str
) -> tuple[List[tuple[int, int]], List[bool]]:
    """Position of each predicted line in the gold text, as a sortable key.

    The key is the start of the line's best fuzzy match in the gold text. A
    line that is too short or matches too weakly keeps the position of the line
    before it, so it stays next to its predicted neighbour; the second list
    marks which lines were placed on their own.
    """
    keys: List[tuple[int, int]] = []
    placed: List[bool] = []
    last = -1
    gold_folded = casefold_letters_for_eval(gold_text)
    for i, text in enumerate(pred_texts):
        found = False
        if len(text) >= _PLACE_MIN_CHARS:
            match = fuzz.partial_ratio_alignment(casefold_letters_for_eval(text), gold_folded)
            if match is not None and match.score >= _PLACE_MIN_SCORE:
                last, found = match.dest_start, True
        keys.append((last, i))
        placed.append(found)
    return keys, placed


def page_alignments(
    line_alignment: AlignmentResult,
) -> List[tuple[str, AlignmentResult, OrderMetrics]]:
    """Whole-page alternatives to the line alignment, with their reading order.

    * ``page``: all predicted text against all gold text, in predicted order.
      Insensitive to where lines break. Its order error is 0: any disorder is
      already charged as edits.
    * ``page_reordered``: the same, with predicted lines sorted by where they
      occur in the gold text. Insensitive to moved blocks such as a swapped
      column, also when the lines are wrapped differently. Its order error is
      the break rate of that reordering.

    Each is a valid alignment of the predicted text to the gold text, so its
    edit count is an upper bound of the true content error, like the line
    alignment's.
    """
    pred_rows, gold_rows = line_alignment.pred_rows, line_alignment.gold_rows
    if not pred_rows or not gold_rows:
        return []
    pred_order = list(range(len(pred_rows)))
    page = _single_unit(pred_rows, gold_rows, pred_order)
    alternatives = [("page", page, OrderMetrics())]

    keys, placed = _gold_positions(
        [clean_text(r.get("text", "")) for r in pred_rows],
        page.pairs[0].gold.text,  # type: ignore[union-attr]
    )
    reordered = [i for _, i in sorted(keys)]
    if reordered != pred_order:
        # Only lines placed on their own count for order: empty or unplaceable
        # lines would otherwise add break-free steps and dilute the error.
        order = order_breaks([k for k, ok in zip(keys, placed) if ok], len(gold_rows))
        alternatives.append(("page_reordered", _single_unit(pred_rows, gold_rows, reordered), order))
    return alternatives
