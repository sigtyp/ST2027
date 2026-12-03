"""Check MDF files against the format rules in the README.

Meant for new Stage 2 gold pages (and usable on submissions). Only rules that
can be checked mechanically are covered:

errors
  * a field value ends with a period (``\\ps v. tr``, not ``\\ps v. tr.``);
  * a value contains an HTML/XML entity (``&quot;``) instead of the character;
  * a homonym number (``\\hm``) is not written in Arabic digits;
  * a block other than the first does not start with ``\\lx`` (only the first
    block of a page may continue an entry from the previous page);
  * a block starts with a line that has no ``\\marker``;
  * a running head of the page (from its Stage 1 gold TSV, when the file sits
    in the dataset layout) appears as an MDF field value.

warnings
  * a marker outside the standard MDF set and the markers the gold uses;
  * a field without a value;
  * ``<b>``/``<i>`` tags in a value (not needed in MDF);
  * a leading byte-order mark.

Usage: ``st2027-check-mdf PATH [PATH ...]`` with MDF files or folders (searched
for ``*.mdf.txt``). Exits with status 1 if any error is found.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence

from st2027.stage2.mdf_parser import MDF_LINE_RE

# Standard MDF markers plus the further markers the MUDIDI gold uses
# (\dl dialect list, \if inflection, \lf/\ln lexical function, \np note on
# phonology, \un/\ue usage notes, ...).
KNOWN_MARKERS = frozenset(
    """
    lx hm lc ph se ps pn sn gv dv ge re we gn rn wn gr rr wr de dn dr ee en er
    cf ce cn cr sy an mr mn va ve vn vr xv xe xn xr xg uv ue un ur ec eg es et bw
    bb pd pdl pdv pde pdn pdr pl sg rf lt sc so st nt np nq ns na nd ng is th tb
    dt pc dl if lf ln lv
    """.split()
)
_ENTITY_RE = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);")
_TAG_RE = re.compile(r"</?[a-z][a-z0-9]*>")
_FINAL_PERIODS = (".", "。")


@dataclass(frozen=True)
class Finding:
    path: Path
    line: int
    level: str  # "error" or "warning"
    message: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.level}: {self.message}"


@dataclass
class _Field:
    marker: str
    value: str
    line: int


def _running_heads(mdf_path: Path) -> List[str]:
    """Running-head texts of the page, from the Stage 1 gold TSV in the dataset layout.

    ``<dict>/Stage 2 MDF file/<page>/<page>.mdf.txt`` ->
    ``<dict>/Stage 1 Gold OCR/<page>/<page>_stage1_GOLD.tsv``. Only header and
    footer lines with at least three letters are used, so page numbers and
    signature marks never match short field values such as ``\\hm 2``. Guide
    words (a running head repeating a headword of the page) also occur in the
    body and are skipped, since they are legitimate ``\\lx`` values.
    """
    page = mdf_path.parent.name
    if mdf_path.parent.parent.name != "Stage 2 MDF file":
        return []
    tsv = mdf_path.parents[2] / "Stage 1 Gold OCR" / page / f"{page}_stage1_GOLD.tsv"
    if not tsv.is_file():
        return []
    heads, body = [], []
    with tsv.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            text = " ".join(_TAG_RE.sub("", row.get("text", "")).split())
            if row.get("column_id") in ("header", "footer"):
                if sum(ch.isalpha() for ch in text) >= 3:
                    heads.append(text)
            else:
                body.append(text)
    body_text = "\n".join(body)
    return [head for head in heads if head not in body_text]


def _blocks(lines: Sequence[str]) -> Iterable[List[tuple[int, str]]]:
    """Blank-line-delimited blocks of (1-based line number, stripped line)."""
    block: List[tuple[int, str]] = []
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if line:
            block.append((number, line))
        elif block:
            yield block
            block = []
    if block:
        yield block


def check_file(path: Path) -> List[Finding]:
    """Return the findings for one MDF file."""
    findings: List[Finding] = []

    def add(line: int, level: str, message: str) -> None:
        findings.append(Finding(path, line, level, message))

    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        add(1, "error", f"not valid UTF-8 ({exc.reason} at byte {exc.start})")
        return findings
    if text.startswith("\ufeff"):
        add(1, "warning", "file starts with a byte-order mark")
        text = text[1:]

    fields: List[_Field] = []
    for index, block in enumerate(_blocks(text.splitlines())):
        first_number, first_line = block[0]
        first = MDF_LINE_RE.match(first_line)
        if first is None:
            add(first_number, "error", "block starts with a line that has no \\marker")
        elif first.group(1) != "lx" and index > 0:
            add(
                first_number,
                "error",
                f"block starts with \\{first.group(1)}, not \\lx (only the first block of a "
                "page may continue an entry from the previous page)",
            )
        for number, line in block:
            match = MDF_LINE_RE.match(line)
            if match:
                fields.append(_Field(match.group(1), (match.group(2) or "").strip(), number))
            elif fields and fields[-1].line < number:
                fields[-1].value = f"{fields[-1].value} {line}".strip()

    heads = set(_running_heads(path))
    for item in fields:
        if item.marker not in KNOWN_MARKERS:
            add(item.line, "warning", f"unknown marker \\{item.marker}")
        if not item.value:
            add(item.line, "warning", f"\\{item.marker} has no value")
            continue
        if item.value.endswith(_FINAL_PERIODS):
            add(item.line, "error", f"\\{item.marker} value ends with a period: {item.value[-30:]!r}")
        entity = _ENTITY_RE.search(item.value)
        if entity:
            add(item.line, "error", f"\\{item.marker} value contains the entity {entity.group()}; write the character itself")
        if item.marker == "hm" and not item.value.isdigit():
            add(item.line, "error", f"\\hm {item.value!r} is not written in Arabic digits")
        if _TAG_RE.search(item.value):
            add(item.line, "warning", f"\\{item.marker} value contains formatting tags (not needed in MDF)")
        if " ".join(_TAG_RE.sub("", item.value).split()) in heads:
            add(item.line, "error", f"\\{item.marker} value is a running head of the page: {item.value!r}")
    return findings


def _mdf_files(paths: Sequence[Path]) -> List[Path]:
    files: List[Path] = []
    for path in paths:
        if path.is_dir():
            files.extend(sorted(path.rglob("*.mdf.txt")))
        else:
            files.append(path)
    return files


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="st2027-check-mdf",
        description="Check MDF files against the ST2027 format rules (see the README).",
    )
    parser.add_argument("paths", nargs="+", type=Path, help="MDF files or folders searched for *.mdf.txt")
    args = parser.parse_args(argv)

    files = _mdf_files(args.paths)
    if not files:
        print("no *.mdf.txt files found", file=sys.stderr)
        return 2
    findings = [finding for path in files for finding in check_file(path)]
    for finding in findings:
        print(finding)
    errors = sum(f.level == "error" for f in findings)
    warnings = len(findings) - errors
    print(f"{len(files)} file(s) checked: {errors} error(s), {warnings} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
