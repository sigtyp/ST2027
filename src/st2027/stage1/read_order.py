"""Read-order metric for Stage 1 flat transcriptions."""

from __future__ import annotations

import Levenshtein

from st2027.stage1.alignment import AlignmentResult
from st2027.stage1.metrics import ReadOrderMetrics


def compute_read_order(alignment: AlignmentResult) -> ReadOrderMetrics:
    """OmniDocBench-style ReadOrderEdit over gold line indices.

    After quick_match alignment:

    1. ``gt = [0, 1, …, n−1]`` for all gold lines.
    2. Sort matched (gold, pred) pairs by predicted line index (``pred.start_index``).
    3. ``pred`` = gold indices in predicted reading order (flattened when a span
       covers multiple lines, as when several gold lines map to one merged pred).
    4. Unmatched gold lines stay in ``gt`` only; unmatched pred lines are omitted.

    Same formula as OmniDocBench ``get_order_paired`` and Stage 2 MDF read order,
    with flat lines in place of annotated layout units.
    """
    n_gold = len(alignment.gold_rows)
    if n_gold == 0:
        return ReadOrderMetrics(read_order_edit=0.0, edit_distance=0, max_length=1)

    gt = list(range(n_gold))

    matched_pairs = [
        pair for pair in alignment.pairs if pair.pred is not None and pair.gold is not None
    ]
    matched_pairs.sort(key=lambda pair: pair.pred.start_index)  # type: ignore[union-attr]

    pred: list[int] = []
    for pair in matched_pairs:
        gold = pair.gold
        assert gold is not None
        pred.extend(range(gold.start_index, gold.end_index + 1))

    dist = Levenshtein.distance(gt, pred)
    maxlen = max(len(pred), len(gt), 1)

    return ReadOrderMetrics(
        read_order_edit=dist / maxlen,
        edit_distance=dist,
        max_length=maxlen,
    )
