"""Stage 2 MDF evaluation: entry detection, field-marker F1, entry and field order."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import DefaultDict, List, Sequence

from st2027.order import OrderMetrics, order_breaks, pooled
from st2027.stage2.mdf_align import align_lines, align_records
from st2027.stage2.mdf_parser import normalize_field_value, parse_mdf
from st2027.stage2.metrics import MdfPageMetrics, PrfCounts
from st2027.text_quality import aggregate_text_quality, merge_character_quality

RECORD_THRESHOLD = 0.6
LINE_THRESHOLD = 0.7

HEADWORD_MARKERS = frozenset({"lx", "lc"})
GLOSS_MARKERS = frozenset({"gn", "ge", "gr", "de", "ue", "un", "xn", "xr", "xe"})

# Marker pairs that count as the same field (national gloss vs national definition,
# English gloss vs English definition).
_MARKER_EQUIVALENCE: dict[str, frozenset[str]] = {
    "gn": frozenset({"gn", "dn"}),
    "dn": frozenset({"gn", "dn"}),
    "de": frozenset({"de", "ge"}),
    "ge": frozenset({"de", "ge"}),
}


def markers_equivalent(gold: str, pred: str) -> bool:
    """Return whether two marker codes belong to the same substitution group."""
    if gold == pred:
        return True
    gold_group = _MARKER_EQUIVALENCE.get(gold, frozenset({gold}))
    pred_group = _MARKER_EQUIVALENCE.get(pred, frozenset({pred}))
    return bool(gold_group & pred_group)


def evaluate_mdf_text(pred_text: str, gold_text: str) -> MdfPageMetrics:
    """Evaluate one predicted MDF page against its gold MDF page."""
    gold_records = parse_mdf(gold_text)
    pred_records = parse_mdf(pred_text)
    record_alignment = align_records(
        gold_records, pred_records, threshold=RECORD_THRESHOLD
    )

    marker_counts = PrfCounts()
    confusion: DefaultDict[str, Counter[str]] = defaultdict(Counter)
    all_value_pairs: List[tuple[str, str]] = []
    headword_pairs: List[tuple[str, str]] = []
    gloss_pairs: List[tuple[str, str]] = []
    field_orders: List[OrderMetrics] = []

    for match in record_alignment.matched:
        gold_record = gold_records[match.gold_index]
        pred_record = pred_records[match.pred_index]
        line_alignment = align_lines(
            gold_record.lines, pred_record.lines, threshold=LINE_THRESHOLD
        )

        if line_alignment.matched:
            # Field order counts only aligned fields; missing ones are already
            # penalized by MDF Fields F1.
            field_orders.append(
                order_breaks(
                    [
                        m.gold_index
                        for m in sorted(line_alignment.matched, key=lambda m: m.pred_index)
                    ],
                    len(gold_record.lines),
                )
            )

        for line_match in line_alignment.matched:
            gold_line = gold_record.lines[line_match.gold_index]
            pred_line = pred_record.lines[line_match.pred_index]
            gold_value = normalize_field_value(gold_line.value)
            pred_value = normalize_field_value(pred_line.value)
            all_value_pairs.append((gold_value, pred_value))
            if gold_line.marker in HEADWORD_MARKERS:
                headword_pairs.append((gold_value, pred_value))
            if gold_line.marker in GLOSS_MARKERS:
                gloss_pairs.append((gold_value, pred_value))
            if markers_equivalent(gold_line.marker, pred_line.marker):
                marker_counts.tp += 1
            else:
                marker_counts.fp += 1
                marker_counts.fn += 1
                confusion[gold_line.marker][pred_line.marker] += 1

        marker_counts.fn += len(line_alignment.missing_gold)
        marker_counts.fp += len(line_alignment.extra_pred)

    for gold_record_idx in record_alignment.missing_gold:
        marker_counts.fn += len(gold_records[gold_record_idx].lines)
    for pred_record_idx in record_alignment.extra_pred:
        marker_counts.fp += len(pred_records[pred_record_idx].lines)

    read_order = order_breaks(
        [m.gold_index for m in sorted(record_alignment.matched, key=lambda m: m.pred_index)],
        len(gold_records),
    )

    return MdfPageMetrics(
        n_gold_records=len(gold_records),
        n_pred_records=len(pred_records),
        record=PrfCounts(
            tp=len(record_alignment.matched),
            fp=len(record_alignment.extra_pred),
            fn=len(record_alignment.missing_gold),
        ),
        marker=marker_counts,
        read_order=read_order,
        field_order=pooled(field_orders),
        field_value_quality=aggregate_text_quality(all_value_pairs),
        headword_quality=aggregate_text_quality(headword_pairs),
        gloss_quality=aggregate_text_quality(gloss_pairs),
        marker_confusion={g: dict(c) for g, c in sorted(confusion.items())},
        missing_headwords=[
            gold_records[i].headword for i in record_alignment.missing_gold
        ],
        extra_headwords=[pred_records[i].headword for i in record_alignment.extra_pred],
    )


def evaluate_mdf_page(pred_path: Path | None, gold_path: Path) -> MdfPageMetrics:
    """Evaluate one MDF file; a missing prediction is scored as an empty page."""
    gold_text = gold_path.read_text(encoding="utf-8-sig")
    pred_text = pred_path.read_text(encoding="utf-8-sig") if pred_path else ""
    return evaluate_mdf_text(pred_text, gold_text)


def page_scores(m: MdfPageMetrics) -> dict:
    """Flat score dictionary for one page."""
    return {
        "Entry_F1": m.entry_f1,
        "Entry_P": m.record.precision,
        "Entry_R": m.record.recall,
        "MDF_Fields_F1": m.mdf_fields_f1,
        "MDF_Fields_P": m.marker.precision,
        "MDF_Fields_R": m.marker.recall,
        "ReadOrderError": m.read_order.error,
        "FieldOrderError": m.field_order.error,
        "Field_Value_GCER": m.field_value_quality.gcer,
        "Field_Value_WER": m.field_value_quality.wer,
        "Headword_GCER": m.headword_quality.gcer,
        "Gloss_GCER": m.gloss_quality.gcer,
    }


def aggregate_scores(results: Sequence[MdfPageMetrics]) -> dict:
    """Pool page results.

    Entry and field counts are summed before computing F1 (micro average);
    character metrics are pooled over all aligned field values; ReadOrderError
    is the mean over pages; FieldOrderError pools the breaks of all paired
    entries.
    """
    record = PrfCounts(
        tp=sum(m.record.tp for m in results),
        fp=sum(m.record.fp for m in results),
        fn=sum(m.record.fn for m in results),
    )
    marker = PrfCounts(
        tp=sum(m.marker.tp for m in results),
        fp=sum(m.marker.fp for m in results),
        fn=sum(m.marker.fn for m in results),
    )
    field_q = merge_character_quality([m.field_value_quality for m in results])
    headword_q = merge_character_quality([m.headword_quality for m in results])
    gloss_q = merge_character_quality([m.gloss_quality for m in results])
    read_order = (
        sum(m.read_order.error for m in results) / len(results) if results else 0.0
    )
    return {
        "Entry_F1": record.f1,
        "Entry_P": record.precision,
        "Entry_R": record.recall,
        "MDF_Fields_F1": marker.f1,
        "MDF_Fields_P": marker.precision,
        "MDF_Fields_R": marker.recall,
        "ReadOrderError": read_order,
        "FieldOrderError": pooled([m.field_order for m in results]).error,
        "Field_Value_GCER": field_q.gcer,
        "Field_Value_WER": field_q.wer,
        "Headword_GCER": headword_q.gcer,
        "Gloss_GCER": gloss_q.gcer,
    }


def page_details(m: MdfPageMetrics) -> dict:
    """Counts and diagnostics for the JSON report."""
    return {
        "n_gold_entries": m.n_gold_records,
        "n_pred_entries": m.n_pred_records,
        "entry_counts": {"tp": m.record.tp, "fp": m.record.fp, "fn": m.record.fn},
        "field_counts": {"tp": m.marker.tp, "fp": m.marker.fp, "fn": m.marker.fn},
        "entry_order": {"breaks": m.read_order.breaks, "steps": m.read_order.steps},
        "field_order": {"breaks": m.field_order.breaks, "steps": m.field_order.steps},
        "marker_confusion": m.marker_confusion,
        "missing_headwords": m.missing_headwords,
        "extra_headwords": m.extra_headwords,
    }
