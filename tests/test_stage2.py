"""Stage 2 regression tests: MDF layout and field order must not cost content scores."""

from st2027.stage2.evaluate import evaluate_mdf_text, page_scores

ENTRY_A = """\\lx DÜM'-O
\\hm 2
\\ps v. tr
\\sn 2
\\ge To burn
\\xv Mö ëdümo adan, idümoke kande
\\xe They burn oil, not candles"""

ENTRY_B = """\\lx CENTETIA
\\pd ocentetiac, ocentetix, ocentet,
\\ps v. n.
\\gn Être unis, s'entendre, ne faire qu'un;
\\xv centetia in toyollo,
\\xn nous nous aimons, nos cœurs sont unis;
\\xv cen-tetia in intlatol,
\\xn ils sont du même avis;
\\xv amo centetia in totlatol,
\\xn nous ne nous entendons point;
\\mr centetl."""

GOLD = f"{ENTRY_A}\n\n{ENTRY_B}\n"


def scores(pred: str, gold: str = GOLD) -> dict:
    return page_scores(evaluate_mdf_text(pred, gold))


def test_identical_page_is_perfect():
    s = scores(GOLD)
    assert (s["Entry_F1"], s["MDF_Fields_F1"], s["ReadOrderError"], s["FieldOrderError"]) == (1, 1, 0, 0)


def test_leading_byte_order_mark_is_ignored():
    assert scores("\ufeff" + GOLD) == scores(GOLD)


def test_entries_without_blank_lines_are_separated():
    s = scores(f"{ENTRY_A}\n{ENTRY_B}\n")
    assert s["Entry_F1"] == 1 and s["MDF_Fields_F1"] == 1


def test_uppercase_values_compare_equal():
    upper = "\n".join(
        line if line.startswith("\\lx") else line.split(" ", 1)[0] + " " + line.split(" ", 1)[1].upper()
        for line in GOLD.splitlines()
        if line
    )
    s = scores(upper.replace("\\lx CENTETIA", "\n\\lx CENTETIA"))
    assert s["MDF_Fields_F1"] == 1 and s["Field_Value_GCER"] == 0


def test_lowercase_and_uppercase_latin_cyrillic_lookalikes():
    gold = "\\lx арo\n\\lc apo\n\\ps prep\n\\ge Bob"
    pred = "\\lx арo\n\\lc APO\n\\ps PREP\n\\ge BOB"
    assert scores(pred, gold)["MDF_Fields_F1"] == 1


def test_swapped_equal_value_fields_keep_their_markers():
    lines = ENTRY_A.splitlines()
    lines[1], lines[3] = lines[3], lines[1]  # \hm 2 <-> \sn 2
    s = scores("\n".join(lines) + "\n\n" + ENTRY_B)
    assert s["MDF_Fields_F1"] == 1
    assert s["FieldOrderError"] > 0


def test_reordered_fields_still_pair_and_cost_only_field_order():
    lines = ENTRY_B.splitlines()
    examples = [line for line in lines if line.startswith(("\\xv", "\\xn"))]
    rest = [line for line in lines[1:] if line not in examples]
    reordered = "\n".join([lines[0], *examples, *rest])
    s = scores(f"{ENTRY_A}\n\n{reordered}\n")
    assert s["Entry_F1"] == 1 and s["MDF_Fields_F1"] == 1
    assert s["FieldOrderError"] > 0


def test_wrong_marker_is_penalized():
    s = scores(GOLD.replace("\\ps v. n.", "\\ge v. n."))
    assert s["Entry_F1"] == 1 and s["MDF_Fields_F1"] < 1


def test_regional_gloss_and_definition_markers_are_equivalent():
    gold = "\\lx ɑ˩˧\n\\ps NOUN\n\\ge Goose\n\\gn 鹅\n\\gr Oie\n"
    pred = "\\lx ɑ˩˧\n\\ps NOUN\n\\de Goose\n\\dn 鹅\n\\dr Oie\n"
    assert scores(pred, gold)["MDF_Fields_F1"] == 1


def test_final_punctuation_of_values_is_not_scored():
    gold = "\\lx DI-ÖK'-HÖ\n\\ps v. tr\n\\ge To irritate\n\\gn 鹅\n\\xv Mö ëdümo adan\n"
    pred = "\\lx DI-ÖK'-HÖ.\n\\ps v. tr.\n\\ge To irritate;\n\\gn 鹅。\n\\xv Mö ëdümo adan,\n"
    s = scores(pred, gold)
    assert s["MDF_Fields_F1"] == 1 and s["Field_Value_GCER"] == 0


def test_punctuation_inside_a_value_is_still_scored():
    gold = "\\lx DI-ÖK'-HÖ\n\\ps v. tr\n\\ge To irritate\n"
    pred = "\\lx DI-ÖK'-HÖ\n\\ps v tr\n\\ge To irritate\n"
    assert scores(pred, gold)["Field_Value_GCER"] > 0


def test_malformed_marker_lines_are_scored_not_dropped():
    s = scores(GOLD + "\n\\??? fabricated fabricated\n")
    assert s["Entry_F1"] < 1 or s["MDF_Fields_F1"] < 1


def test_marker_on_its_own_line_takes_the_wrapped_value():
    pred = GOLD.replace("\\ge To burn", "\\ge\nTo burn")
    assert scores(pred)["MDF_Fields_F1"] == 1


def test_empty_page_against_empty_gold_is_perfect():
    s = scores("", "")
    assert s["Entry_F1"] == 1 and s["MDF_Fields_F1"] == 1
