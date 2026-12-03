"""Reading-order error for a predicted sequence of gold positions.

The input is the gold positions of the matched units (lines, entries, or fields)
listed in the order the prediction gives them. The error is 1 - edge accuracy
(Reading Order Inference for Complex Document Layouts, 2026): the share of
steps that go to a unit that is not the next one in gold order (a **jump**).
Moving a whole block costs only the jumps at its borders; every unit that is
not followed by its gold successor costs one jump, however far it is off.

Units missing from the prediction do not break an edge: the successor of a unit
is the next gold unit that the prediction contains, because missing content is
already penalized by the content metrics.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence


@dataclass
class OrderMetrics:
    """Jump counts for one sequence (or several pooled sequences)."""

    breaks: int = 0
    steps: int = 0

    @property
    def error(self) -> float:
        """1 - edge accuracy: jumps per step, capped at 1."""
        if not self.steps:
            return 0.0
        return min(1.0, self.breaks / self.steps)


def order_breaks(predicted_gold_positions: Sequence[Any], n_gold: int) -> OrderMetrics:
    """Count jumps in ``predicted_gold_positions``.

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
    return OrderMetrics(
        breaks=sum(1 for a, b in zip(ranks, ranks[1:]) if b != a + 1),
        steps=len(ranks) - 1,
    )


def pooled(metrics: Sequence[OrderMetrics]) -> OrderMetrics:
    """Sum the counts across sequences."""
    return OrderMetrics(
        breaks=sum(m.breaks for m in metrics),
        steps=sum(m.steps for m in metrics),
    )
