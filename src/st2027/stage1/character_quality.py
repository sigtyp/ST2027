"""Character recognition quality for semantically aligned Stage 1 spans."""

import grapheme
import jiwer
import Levenshtein

from st2027.stage1.alignment import AlignmentResult
from st2027.stage1.metrics import CharacterQualityMetrics
from st2027.stage1.tag_parser import casefold_letters_for_eval

_JIWER_WORD_TRANSFORM = jiwer.Compose([jiwer.ReduceToListOfListOfWords()])


def compute_character_quality(alignment: AlignmentResult) -> CharacterQualityMetrics:
    """Compute TextEdit, GCER, and WER after semantic span alignment."""
    total_grapheme_edits = 0
    total_graphemes_gold = 0
    total_graphemes_pred = 0
    total_words_gold = 0
    matched = missing = extra = 0
    text_edit_sum = 0.0

    gold_spans: list[str] = []
    pred_spans: list[str] = []

    for pair in alignment.pairs:
        g = pair.gold.text if pair.gold else ""
        p = pair.pred.text if pair.pred else ""

        if pair.gold and pair.pred:
            matched += 1
        elif pair.gold:
            missing += 1
        elif pair.pred:
            extra += 1

        pg = list(grapheme.graphemes(casefold_letters_for_eval(p)))
        gg = list(grapheme.graphemes(casefold_letters_for_eval(g)))
        edits = Levenshtein.distance(pg, gg)
        total_grapheme_edits += edits
        # TextEdit from the same final texts as GCER (missing/extra units are 1).
        text_edit_sum += edits / max(len(pg), len(gg)) if (pg or gg) else 0.0
        total_graphemes_gold += len(gg)
        total_graphemes_pred += len(pg)
        total_words_gold += len(g.split())
        gold_spans.append(casefold_letters_for_eval(g))
        pred_spans.append(casefold_letters_for_eval(p))

    total_word_edits = 0
    if gold_spans or pred_spans:
        word_output = jiwer.process_words(
            gold_spans,
            pred_spans,
            reference_transform=_JIWER_WORD_TRANSFORM,
            hypothesis_transform=_JIWER_WORD_TRANSFORM,
        )
        total_word_edits = (
            word_output.substitutions + word_output.deletions + word_output.insertions
        )

    text_edit = text_edit_sum / len(alignment.pairs) if alignment.pairs else 0.0
    # Denominators of at least 1: text predicted for an empty gold page counts.
    gcer = total_grapheme_edits / max(total_graphemes_gold, 1)
    wer = total_word_edits / max(total_words_gold, 1)

    return CharacterQualityMetrics(
        text_edit=text_edit,
        gcer=gcer,
        wer=wer,
        total_graphemes_gold=total_graphemes_gold,
        total_graphemes_pred=total_graphemes_pred,
        total_grapheme_edits=total_grapheme_edits,
        total_words_gold=total_words_gold,
        total_word_edits=total_word_edits,
        matched_spans=matched,
        missing_spans=missing,
        extra_spans=extra,
    )
