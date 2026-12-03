"""st2027-check-mdf: README format rules for Stage 2 MDF pages."""

from pathlib import Path

from st2027.stage2.check_mdf import check_file, main

VALID = """\\gn remainder of an entry from the previous page
\\mr cen, teca

\\lx DI-ÖK'-HÖ
\\hm 3
\\ps v. tr
\\ge To irritate, incense

\\lx ɑ˩˧
\\ge Goose
\\gn 鹅
\\gr Oie
"""


def findings(tmp_path: Path, text: str, name: str = "page_1.mdf.txt") -> list[tuple[str, str]]:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return [(f.level, f.message) for f in check_file(path)]


def errors(tmp_path: Path, text: str) -> list[str]:
    return [message for level, message in findings(tmp_path, text) if level == "error"]


def test_valid_page_passes(tmp_path):
    assert findings(tmp_path, VALID) == []


def test_final_period_is_an_error(tmp_path):
    assert any("ends with a period" in e for e in errors(tmp_path, VALID.replace("\\ps v. tr", "\\ps v. tr.")))


def test_final_chinese_full_stop_is_an_error(tmp_path):
    assert any("ends with a period" in e for e in errors(tmp_path, VALID.replace("\\gn 鹅", "\\gn 鹅。")))


def test_period_inside_a_value_is_allowed(tmp_path):
    assert errors(tmp_path, VALID.replace("To irritate, incense", "To irritate (see Diök. I.) now")) == []


def test_roman_homonym_number_is_an_error(tmp_path):
    assert any("Arabic digits" in e for e in errors(tmp_path, VALID.replace("\\hm 3", "\\hm III")))


def test_entity_is_an_error(tmp_path):
    assert any("&quot;" in e for e in errors(tmp_path, VALID.replace("To irritate", "To &quot;irritate&quot;")))


def test_only_the_first_block_may_start_without_lx(tmp_path):
    bad = VALID.replace("\\lx ɑ˩˧\n", "")
    assert any("not \\lx" in e for e in errors(tmp_path, bad))


def test_running_head_as_value_is_an_error(tmp_path):
    dictionary = tmp_path / "Nahuatl-French"
    tsv = dictionary / "Stage 1 Gold OCR" / "page_74" / "page_74_stage1_GOLD.tsv"
    mdf = dictionary / "Stage 2 MDF file" / "page_74" / "page_74.mdf.txt"
    tsv.parent.mkdir(parents=True)
    mdf.parent.mkdir(parents=True)
    tsv.write_text(
        "column_id\tline_number\ttext\n"
        "header\t\t74\n"
        "header\t\tDICTIONNAIRE DE LA LANGUE NAHUATL.\n"
        "left\t1\t<b>CENTEMILLI</b>, s. Une semaille.\n",
        encoding="utf-8",
    )
    mdf.write_text("\\nt DICTIONNAIRE DE LA LANGUE NAHUATL.\n\n\\lx CENTEMILLI\n\\ps s\n", encoding="utf-8")
    messages = [f.message for f in check_file(mdf) if f.level == "error"]
    assert any("running head" in m for m in messages)


def test_exit_status_reflects_errors(tmp_path, capsys):
    good, bad = tmp_path / "good", tmp_path / "bad"
    good.mkdir()
    bad.mkdir()
    (good / "page_1.mdf.txt").write_text(VALID, encoding="utf-8")
    (bad / "page_1.mdf.txt").write_text(VALID.replace("\\hm 3", "\\hm III"), encoding="utf-8")
    assert main([str(good)]) == 0
    assert main([str(bad)]) == 1
