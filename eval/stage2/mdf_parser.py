"""Parse Toolbox MDF text into blank-line-delimited lexicon records."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import List

# A field line: backslash, marker (any non-space characters), optional value.
MDF_LINE_RE = re.compile(r"^\\(\S+)(?:\s+(.*))?$")
RECORD_MARKER = "lx"

# Look-alike Latin/Cyrillic letters folded to one code point before comparison,
# so script confusions between them are not scored. Text is lowercased first,
# so the map holds lowercase forms and covers both cases (B/В, P/Р, Ə/Ә).
HOMOGLYPH_MAP: dict[str, str] = {
    "b": "в",  # Latin b (U+0062) -> Cyrillic ve (U+0432); uppercase B/В look alike
    "p": "р",  # Latin p (U+0070) -> Cyrillic er (U+0440)
    "ə": "ә",  # Latin schwa (U+0259) -> Cyrillic schwa (U+04D9)
}


def normalize_text(text: str) -> str:
    """Lowercase, fold homoglyphs, strip, and map commas to semicolons."""
    text = text.strip().lower()
    for latin_char, cyrillic_char in HOMOGLYPH_MAP.items():
        text = text.replace(latin_char, cyrillic_char)
    return text.replace(",", ";")


@dataclass(frozen=True)
class FieldLine:
    """One ``\\marker value`` line."""

    marker: str
    value: str
    line_index: int


@dataclass
class MdfRecord:
    """One lexicon entry: the fields from one ``\\lx`` (or one block) to the next."""

    index: int
    lines: List[FieldLine] = field(default_factory=list)

    @property
    def headword(self) -> str:
        for line in self.lines:
            if line.marker == "lx":
                return line.value
        return ""

    def _values(self) -> List[str]:
        return [normalize_field_value(line.value) for line in self.lines if line.value.strip()]

    def fingerprint(self) -> str:
        """Normalized field values in written order, joined by spaces (markers excluded)."""
        return " ".join(self._values())

    def sorted_fingerprint(self) -> str:
        """The same values sorted, so the comparison ignores field order."""
        return " ".join(sorted(self._values()))


# Punctuation at the end of a value is not compared: the MDF manual leaves it
# off data fields (MDF adds it when printing) and keeps it in free-form fields.
FINAL_PUNCTUATION_RE = re.compile(r"[\s.,;:。，；：]+$")


def normalize_field_value(value: str) -> str:
    """Normalize a field value for fingerprinting, alignment and value scores.

    NFC, lowercase with homoglyph folding, commas as semicolons, no ``<b>``/``<i>``
    tags, collapsed whitespace, and no punctuation at the end (``.`` ``,`` ``;``
    ``:`` and their full-width forms), so ``v. tr`` and ``v. tr.`` are equal.
    """
    text = unicodedata.normalize("NFC", value.strip())
    text = normalize_text(text)
    text = re.sub(r"</?[bi]>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)
    return FINAL_PUNCTUATION_RE.sub("", text.strip())


def parse_mdf(text: str) -> List[MdfRecord]:
    """Parse MDF text into records.

    A record ends at a blank line and also before every ``\\lx`` line, so
    entries written without blank lines between them (valid in Toolbox, where
    the record marker delimits records) are still separated.

    A non-blank line without a leading ``\\marker`` continues the field above
    it, as in Toolbox standard format, and is joined to that field's value with
    a space. One that opens a record (a page continuing a field begun on the
    previous page) is kept as a field with an empty marker.

    Any ``\\`` followed by non-space characters is a marker, so a malformed
    marker (``\\??? text``) is kept and scored as a field rather than dropped.
    A marker on its own line takes its value from the continuation lines that
    follow; a field that ends up with no value is ignored.

    Args:
        text: Raw MDF file contents.

    Returns:
        Records in file order with 0-based indices.
    """
    records: List[MdfRecord] = []
    block_lines: List[FieldLine] = []
    line_index = 0

    for raw in text.removeprefix("\ufeff").splitlines():
        stripped = raw.strip()
        if not stripped:
            if block_lines:
                records.append(MdfRecord(index=len(records), lines=block_lines))
                block_lines = []
            continue
        match = MDF_LINE_RE.match(stripped)
        if not match:
            if block_lines:
                previous = block_lines[-1]
                block_lines[-1] = FieldLine(
                    marker=previous.marker,
                    value=f"{previous.value} {stripped}".strip(),
                    line_index=previous.line_index,
                )
            else:
                block_lines.append(
                    FieldLine(marker="", value=stripped, line_index=line_index)
                )
                line_index += 1
            continue
        if match.group(1) == RECORD_MARKER and block_lines:
            records.append(MdfRecord(index=len(records), lines=block_lines))
            block_lines = []
        block_lines.append(
            FieldLine(marker=match.group(1), value=match.group(2) or "", line_index=line_index)
        )
        line_index += 1

    if block_lines:
        records.append(MdfRecord(index=len(records), lines=block_lines))
    for record in records:
        record.lines = [line for line in record.lines if line.value.strip()]
    return [
        MdfRecord(index=i, lines=record.lines)
        for i, record in enumerate(r for r in records if r.lines)
    ]
