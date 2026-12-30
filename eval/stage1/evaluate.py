"""Stage 1 evaluation: one flat transcription page against its gold page."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Sequence

from st2027.stage1.alignment import (
    align_lines_quick_match,
    gold_placements,
    page_alignments,
    reading_order,
)
from st2027.stage1.character_quality import compute_character_quality
from st2027.stage1.markup_quality import compute_markup_quality
from st2027.stage1.metrics import Stage1Metrics, TagMetrics


def load_flat_lines(path: Path) -> List[str]:
    """Read a flat transcription file into lines."""
    text = path.read_text(encoding="utf-8-sig")
    return text.splitlines() if text else []


def _lines_to_rows(lines: Sequence[str]) -> List[Dict[str, str]]:
    return [
        {"column_id": "single", "line_number": str(i), "text": line}
        for i, line in enumerate(lines, start=1)
    ]


def evaluate_flat_lines(pred_lines: Sequence[str], gold_lines: Sequence[str]) -> Stage1Metrics:
    """Score predicted flat lines against gold flat lines.

    Content metrics (TextEdit, GCER, WER, markup) use whichever alignment gives
    the fewest grapheme edits: the line alignment, the whole page in predicted
    order, or the whole page with lines sorted by their position in the gold
    text (see ``page_alignments``). ReadOrderError is measured the same way for
    every page, from where each predicted line occurs in the gold text (see
    ``reading_order``), so it does not depend on which alignment won.
    """
    gold_rows = _lines_to_rows(gold_lines)
    line_alignment = align_lines_quick_match(_lines_to_rows(pred_lines), gold_rows)
    placements = gold_placements(line_alignment)
    best_name, best = "lines", line_alignment
    best_quality = compute_character_quality(line_alignment)
    candidates = [placements, gold_placements(line_alignment, local_first=False)]
    for name, alternative in page_alignments(line_alignment, candidates):
        quality = compute_character_quality(alternative)
        if quality.total_grapheme_edits < best_quality.total_grapheme_edits:
            best_name, best, best_quality = name, alternative, quality
    return Stage1Metrics(
        character_quality=best_quality,
        markup_quality=compute_markup_quality(best),
        read_order=reading_order(placements, gold_rows),
        content_alignment=best_name,
    )


def evaluate_flat_page(pred_path: Path | None, gold_path: Path) -> Stage1Metrics:
    """Evaluate one flat file; a missing prediction is scored as an empty page."""
    pred_lines = load_flat_lines(pred_path) if pred_path else []
    return evaluate_flat_lines(pred_lines, load_flat_lines(gold_path))


def page_scores(m: Stage1Metrics) -> dict:
    """Flat score dictionary for one page."""
    cq, mq = m.character_quality, m.markup_quality
    return {
        "TextEdit": cq.text_edit,
        "GCER": cq.gcer,
        "WER": cq.wer,
        "Markup_F1": mq.typography.f1,
        "Bold_F1": mq.bold.f1,
        "Italic_F1": mq.italic.f1,
        "ReadOrderError": m.read_order.error,
    }


def aggregate_scores(results: Sequence[Stage1Metrics]) -> dict:
    """Pool page results.

    GCER and WER divide pooled edits by pooled gold graphemes/words; TextEdit is
    the span-weighted mean; markup F1 uses pooled TP/FP/FN; ReadOrderError is the
    mean over pages.
    """
    cqs = [m.character_quality for m in results]
    graphemes_gold = sum(c.total_graphemes_gold for c in cqs)
    words_gold = sum(c.total_words_gold for c in cqs)
    spans = [c.matched_spans + c.missing_spans + c.extra_spans for c in cqs]
    total_spans = sum(spans)

    def pooled(tags: Sequence[TagMetrics]) -> TagMetrics:
        return TagMetrics(
            true_positives=sum(t.true_positives for t in tags),
            false_positives=sum(t.false_positives for t in tags),
            false_negatives=sum(t.false_negatives for t in tags),
        )

    bold = pooled([m.markup_quality.bold for m in results])
    italic = pooled([m.markup_quality.italic for m in results])
    typography = pooled([bold, italic])
    return {
        "TextEdit": (
            sum(c.text_edit * n for c, n in zip(cqs, spans)) / total_spans
            if total_spans
            else 0.0
        ),
        "GCER": sum(c.total_grapheme_edits for c in cqs) / max(graphemes_gold, 1),
        "WER": sum(c.total_word_edits for c in cqs) / max(words_gold, 1),
        "Markup_F1": typography.f1,
        "Bold_F1": bold.f1,
        "Italic_F1": italic.f1,
        "ReadOrderError": (
            sum(m.read_order.error for m in results) / len(results)
            if results
            else 0.0
        ),
    }


def page_details(m: Stage1Metrics) -> dict:
    """Counts used by the pooled aggregate, for the JSON report."""
    cq, mq = m.character_quality, m.markup_quality
    return {
        "gold_graphemes": cq.total_graphemes_gold,
        "grapheme_edits": cq.total_grapheme_edits,
        "gold_words": cq.total_words_gold,
        "word_edits": cq.total_word_edits,
        "lines": {
            "matched": cq.matched_spans,
            "missing": cq.missing_spans,
            "extra": cq.extra_spans,
        },
        "markup_counts": {
            tag: {
                "tp": counts.true_positives,
                "fp": counts.false_positives,
                "fn": counts.false_negatives,
            }
            for tag, counts in (("bold", mq.bold), ("italic", mq.italic))
        },
        "read_order": {"breaks": m.read_order.breaks, "steps": m.read_order.steps},
        "content_alignment": m.content_alignment,
    }
