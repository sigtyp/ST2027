"""Reading-order error as the rate of breaks in the predicted sequence.

The input is the gold positions of the matched units (lines, entries, or fields)
listed in predicted order. A break is a step from one unit to the next that is
not a step to the next matched gold unit. Moving a block of units costs only the
two or three breaks at its edges, so a swapped column is penalized about as much
as one misplaced line, while a scrambled order still scores close to 1.

Units missing from the prediction are skipped (they are penalized by the content
metrics), so they do not create breaks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence


@dataclass
class OrderMetrics:
    """Break counts for one sequence (or several pooled sequences)."""

    breaks: int = 0
    steps: int = 0

    @property
    def error(self) -> float:
        return self.breaks / self.steps if self.steps else 0.0


def order_breaks(predicted_gold_positions: Sequence[Any], n_gold: int) -> OrderMetrics:
    """Count breaks in ``predicted_gold_positions``.

    Args:
        predicted_gold_positions: Gold position of each matched unit, in the
            order the prediction gives them: distinct, sortable values such as
            gold indices or ``(character offset, tie-break)`` tuples.
        n_gold: Number of gold units. When the gold is non-empty but nothing was
            matched, no order was recovered and the error is 1.
    """
    if not predicted_gold_positions:
        return OrderMetrics(breaks=1, steps=1) if n_gold else OrderMetrics()
    rank = {g: r for r, g in enumerate(sorted(predicted_gold_positions))}
    ranks = [rank[g] for g in predicted_gold_positions]
    breaks = sum(1 for a, b in zip(ranks, ranks[1:]) if b != a + 1)
    return OrderMetrics(breaks=breaks, steps=len(ranks) - 1)


def pooled(metrics: Sequence[OrderMetrics]) -> OrderMetrics:
    """Sum break counts across sequences."""
    return OrderMetrics(
        breaks=sum(m.breaks for m in metrics),
        steps=sum(m.steps for m in metrics),
    )
