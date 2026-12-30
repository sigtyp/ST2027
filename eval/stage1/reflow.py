"""Merge neighbouring alignment units whose line boundaries differ (reflow).

quick_match pairs lines one-to-one, merges several predicted lines into one
gold line, and attaches gold lines a predicted line contains. It cannot pair a
run of gold lines with a run of predicted lines whose breaks fall in different
places (the same text wrapped at another width), so it scores the shifted words
as deletions plus insertions.

This pass merges two units when they are neighbours on both sides (their gold
lines are consecutive and their predicted lines are consecutive) and the joined
texts match better than the two units separately: fewer grapheme edits and a
normalized error no higher than either unit's. Unrelated neighbours do not
match better when joined, so genuine errors keep their cost.
"""

from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

import grapheme
import Levenshtein

from st2027.stage1.tag_parser import casefold_letters_for_eval, normalize_line_text

Indices = Tuple[int, ...]


class _Costs:
    """Grapheme edit counts for (gold lines, pred lines) combinations, cached."""

    def __init__(self, norm_gold: Sequence[str], norm_pred: Sequence[str]) -> None:
        self._gold = norm_gold
        self._pred = norm_pred
        self._text: Dict[Tuple[str, Indices], List[str]] = {}
        self._cost: Dict[Tuple[Indices, Indices], Tuple[int, int]] = {}

    def _graphemes(self, side: str, indices: Indices) -> List[str]:
        key = (side, indices)
        if key not in self._text:
            lines = self._gold if side == "g" else self._pred
            text = normalize_line_text(" ".join(lines[i] for i in indices if lines[i]))
            self._text[key] = list(grapheme.graphemes(casefold_letters_for_eval(text)))
        return self._text[key]

    def edits(self, gold: Indices, pred: Indices) -> Tuple[int, int]:
        """Return (grapheme edits, longer side length)."""
        key = (gold, pred)
        if key not in self._cost:
            g = self._graphemes("g", gold)
            p = self._graphemes("p", pred)
            self._cost[key] = (Levenshtein.distance(p, g), max(len(g), len(p)))
        return self._cost[key]


def _ned(edits: int, length: int) -> float:
    return edits / length if length else 0.0


def _follows(first: Indices, second: Indices) -> bool:
    """True if ``second`` starts right after ``first``, or either side is empty."""
    return not first or not second or second[0] == first[-1] + 1


def merge_neighbouring_units(
    raw_matches: List[Dict[str, object]],
    norm_gold: Sequence[str],
    norm_pred: Sequence[str],
) -> List[Dict[str, object]]:
    """Merge units whose line boundaries are shifted against each other.

    ``raw_matches`` are quick_match units with ``gold_indices``,
    ``pred_indices`` and ``edit``. Merged units get ``edit`` recomputed as the
    grapheme NED of their joined texts; untouched units are returned as given.
    """
    costs = _Costs(norm_gold, norm_pred)
    units: Dict[int, Dict[str, object]] = {}
    for uid, match in enumerate(raw_matches):
        units[uid] = {
            **match,
            "gold_indices": sorted(match["gold_indices"]),  # type: ignore[arg-type]
            "pred_indices": sorted(match["pred_indices"]),  # type: ignore[arg-type]
        }
    next_id = len(units)

    while True:
        gold_owner = {g: uid for uid, u in units.items() for g in u["gold_indices"]}  # type: ignore[union-attr]
        pred_owner = {p: uid for uid, u in units.items() for p in u["pred_indices"]}  # type: ignore[union-attr]
        best: Tuple[int, int, int] | None = None  # (gain, uid, vid)
        for uid, u in units.items():
            ug: Indices = tuple(u["gold_indices"])  # type: ignore[arg-type]
            up: Indices = tuple(u["pred_indices"])  # type: ignore[arg-type]
            neighbours = set()
            if ug:
                neighbours.add(gold_owner.get(ug[-1] + 1))
            if up:
                neighbours.add(pred_owner.get(up[-1] + 1))
            neighbours.discard(None)
            neighbours.discard(uid)
            for vid in neighbours:
                v = units[vid]
                vg: Indices = tuple(v["gold_indices"])  # type: ignore[arg-type]
                vp: Indices = tuple(v["pred_indices"])  # type: ignore[arg-type]
                if not (_follows(ug, vg) and _follows(up, vp)):
                    continue
                cu, lu = costs.edits(ug, up)
                cv, lv = costs.edits(vg, vp)
                cm, lm = costs.edits(ug + vg, up + vp)
                if cm < cu + cv and _ned(cm, lm) <= min(_ned(cu, lu), _ned(cv, lv)):
                    gain = cu + cv - cm
                    if best is None or gain > best[0]:
                        best = (gain, uid, vid)
        if best is None:
            break
        _, uid, vid = best
        u, v = units.pop(uid), units.pop(vid)
        gold = list(u["gold_indices"]) + list(v["gold_indices"])  # type: ignore[arg-type]
        pred = list(u["pred_indices"]) + list(v["pred_indices"])  # type: ignore[arg-type]
        cm, lm = costs.edits(tuple(gold), tuple(pred))
        units[next_id] = {"gold_indices": gold, "pred_indices": pred, "edit": _ned(cm, lm)}
        next_id += 1

    return list(units.values())
