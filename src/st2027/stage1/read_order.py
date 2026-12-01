"""Read-order metric for Stage 1 flat transcriptions."""

from __future__ import annotations

from st2027.order import OrderMetrics, order_breaks
from st2027.stage1.alignment import AlignmentResult


def compute_read_order(alignment: AlignmentResult) -> OrderMetrics:
    """ReadOrderError over the gold lines matched by quick_match.

    Matched units are sorted by the position of their first predicted line; the
    gold lines each unit actually contains are read off in that order (several
    gold lines when the prediction merged them into one line). The break rate of
    that sequence is the score. Unmatched gold and predicted lines are skipped.
    """
    matched = [p for p in alignment.pairs if p.pred is not None and p.gold is not None]
    matched.sort(key=lambda p: p.pred.start_index)  # type: ignore[union-attr]
    sequence = [i for p in matched for i in p.gold.indices]  # type: ignore[union-attr]
    return order_breaks(sequence, len(alignment.gold_rows))
