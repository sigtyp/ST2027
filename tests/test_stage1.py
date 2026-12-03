"""Stage 1 regression tests: layout differences must not cost content scores."""

import textwrap

import pytest

from st2027.stage1.evaluate import evaluate_flat_lines, page_scores
from st2027.stage1.tag_parser import parse_tagged_lines

HEADER = ["ABA 12 ABU", "Key: Ä as in father; Ñ as ng."]


_GLOSSES = [
    "a basket woven from palm leaves",
    "to sweep the yard before dawn",
    "the smoke that rises from wet wood",
    "a small drum played at weddings",
    "to borrow salt from a neighbour",
    "the bend of a river near the market",
    "a song sung while pounding yams",
    "to measure cloth with the forearm",
    "the second rain of the season",
    "a stool carved from one log",
    "to call goats home at dusk",
    "the shadow under a canoe",
    "a riddle told to children",
    "to plait a rope from bark",
    "the first fruit of a young tree",
    "a lamp that burns palm oil",
]
_HEADWORDS = ["ABAK", "BÖÑ", "DÏM", "EKÖM", "FIAK", "IKÄ", "KÖP", "MBÖ",
              "NDÖ", "ÖDÜ", "SÄK", "TÖÑ", "UBÖK", "USAN", "YÖP", "ÑKÄ"]


def _entries(start: int, n: int) -> list[str]:
    """Synthetic dictionary entries; every printed line is distinct."""
    return [
        f"<b>{_HEADWORDS[i]}</b>, <i>n.</i> {_GLOSSES[i].capitalize()}; "
        f"as in Ebi {_HEADWORDS[i].lower()} ke ufök, <i>{_GLOSSES[(i + 5) % 16]}</i>."
        for i in range(start, start + n)
    ]


def _wrap(lines: list[str], width: int) -> list[str]:
    return textwrap.wrap(" ".join(lines), width=width, break_long_words=False, break_on_hyphens=False)


LEFT = _wrap(_entries(0, 8), 42)
RIGHT = _wrap(_entries(8, 8), 42)
PAGE = HEADER + LEFT + RIGHT


def scores(pred: list[str], gold: list[str] = PAGE) -> dict:
    return page_scores(evaluate_flat_lines(pred, gold))


def test_identical_page_is_perfect():
    s = scores(PAGE)
    assert (s["GCER"], s["WER"], s["ReadOrderError"], s["Markup_F1"]) == (0, 0, 0, 1)


@pytest.mark.parametrize("width", [30, 60, 90])
def test_rewrapped_page_costs_nothing(width):
    # Same words in the same order, broken at another width.
    s = scores(_wrap(PAGE, width))
    assert s["GCER"] == 0 and s["WER"] == 0
    assert s["Markup_F1"] == 1
    assert s["ReadOrderError"] == 0


def test_shifted_break_between_two_lines_costs_nothing():
    pred = list(PAGE)
    first, second = pred[3].rsplit(" ", 1)
    pred[3], pred[4] = first, f"{second} {pred[4]}"
    s = scores(pred)
    assert (s["GCER"], s["WER"], s["ReadOrderError"]) == (0, 0, 0)


def test_swapped_columns_cost_only_order():
    s = scores(HEADER + RIGHT + LEFT)
    assert s["GCER"] == 0 and s["WER"] == 0
    assert 0 < s["ReadOrderError"] < 0.1


def test_swapped_and_rewrapped_columns_cost_only_order():
    s = scores(HEADER + _wrap(RIGHT, 55) + _wrap(LEFT, 55))
    assert s["GCER"] == 0 and s["WER"] == 0
    assert 0 < s["ReadOrderError"] < 0.2


def test_reversed_page_is_heavily_penalized_for_order():
    assert scores(PAGE[::-1])["ReadOrderError"] > 0.85


def test_interleaved_columns_are_penalized_like_a_scrambled_page():
    interleaved = HEADER + [x for pair in zip(LEFT, RIGHT) for x in pair]
    interleaved += LEFT[len(RIGHT):] + RIGHT[len(LEFT):]
    assert scores(interleaved)["ReadOrderError"] > 0.85


@pytest.mark.parametrize("filler", ["", "<sup></sup>"])
def test_padding_lines_cannot_dilute_order_error(filler):
    reversed_page = PAGE[::-1]
    padded = [x for line in reversed_page for x in (line, filler, filler)]
    assert scores(padded)["ReadOrderError"] > 0.85


def test_repeated_gold_substring_cannot_dilute_order_error():
    padded = PAGE[::-1] + [PAGE[5][:6]] * 400
    assert scores(padded)["ReadOrderError"] > 0.85


def test_appended_gold_fragments_in_order_cannot_dilute_order_error():
    fragments = [line[:6] for line in PAGE] * 10
    assert scores(PAGE[::-1] + fragments)["ReadOrderError"] > 0.95


def test_short_identical_page_has_no_order_error():
    assert scores(["2 U"], ["2 U"])["ReadOrderError"] == 0


def test_real_text_errors_are_still_counted():
    pred = [line.replace("the", "teh") for line in PAGE]
    s = scores(pred)
    assert s["GCER"] > 0.01 and s["WER"] > 0.03


@pytest.mark.parametrize("pad", [1, 10, 100])
def test_appended_junk_lines_are_counted(pad):
    base = PAGE[:3] + ["XXXXXX"] + PAGE[4:]
    without = evaluate_flat_lines(base, PAGE).character_quality
    with_pad = evaluate_flat_lines(base + ["ZZZZZZ"] * pad, PAGE).character_quality
    # Every junk character is an insertion (plus a separator in whole-page mode).
    assert with_pad.total_grapheme_edits >= without.total_grapheme_edits + 6 * pad
    assert with_pad.gcer > without.gcer


def test_junk_lines_against_short_gold_are_all_counted():
    q = evaluate_flat_lines(["ABCDEF"] * 10, HEADER).character_quality
    assert q.total_graphemes_pred >= 60


def test_text_for_an_empty_gold_page_counts_as_errors():
    q = evaluate_flat_lines(["DIM 4 DUT"], []).character_quality
    assert q.gcer == 9 and q.wer == 3 and q.total_word_edits == 3


def test_tag_spanning_a_line_break_equals_closed_and_reopened_tags():
    gold = ["Odïme uyu ke itöñ, <i>He makes his</i>", "<i>voice big in his throat.</i>"]
    pred = ["Odïme uyu ke itöñ, <i>He makes his", "voice big in his throat.</i>"]
    assert scores(pred, gold)["Markup_F1"] == 1


def test_adjacent_same_style_fragments_form_one_word():
    gold = ["<b>DÏM'-E</b>, <i>v.</i>, <b>DUM'-E</b>, <i>v. tr.</i> To make"]
    pred = ["<b>DÏ</b><b>M'-E</b>, <i>v.</i>, <b>DU</b><b>M'-E</b>, <i>v. tr.</i> To make"]
    s = scores(pred, gold)
    assert s["Markup_F1"] == 1 and s["Bold_F1"] == 1


def test_unclosed_tag_ends_at_its_own_line():
    words = parse_tagged_lines(["<b>head", "plain words", "<b>x</b> y"])
    assert words[0] == [("head", frozenset({"b"}))]
    assert all(tags == frozenset() for _, tags in words[1])


def test_missing_markup_is_penalized():
    pred = [line.replace("<b>", "").replace("</b>", "") for line in PAGE]
    s = scores(pred)
    assert s["Bold_F1"] == 0 and s["GCER"] == 0


def test_moving_a_line_break_before_punctuation_keeps_markup():
    gold = ["<b>ЭЙӇЭК</b> 1) гудеть; 2) кричать; рычать (<i>о животных</i>)"]
    pred = ["<b>ЭЙӇЭК</b> 1) гудеть; 2) кричать; рычать", "(<i>о животных</i>)"]
    s = scores(pred, gold)
    assert s["Markup_F1"] == 1 and s["Italic_F1"] == 1


def test_page_without_markup_scores_markup_as_perfect():
    plain = [line.replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", "") for line in PAGE]
    assert scores(plain, plain)["Markup_F1"] == 1


def test_missing_second_half_costs_content_not_order():
    half = PAGE[: len(PAGE) // 2]
    s = scores(half)
    assert s["GCER"] > 0.3
    assert s["ReadOrderError"] == 0


def test_text_edit_agrees_with_gcer_for_joined_lines():
    joined = [" ".join(PAGE[i : i + 2]) for i in range(0, len(PAGE), 2)]
    s = scores(joined)
    assert s["GCER"] == 0 and s["TextEdit"] == 0
