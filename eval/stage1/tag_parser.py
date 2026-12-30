"""
Utilities for parsing inline HTML tags (<b>, <i>, etc.) in dictionary text.

Provides:
- strip_tags()                    : remove all HTML tags, return plain text
- parse_tagged_lines()            : split a document into per-line (word, tags) lists
- normalize_unicode()             : NFC-normalise for consistent comparison
- normalize_line_text()           : NFC, collapse whitespace, space before punct
- normalize_line_for_markup()     : tagged line normalisation before word parsing
- normalize_word_for_markup_align : word key for fuzzy typography alignment
"""

import re
import unicodedata
from typing import FrozenSet, List, Sequence, Tuple

# Matches opening or closing HTML-style tags: <b>, </i>, <sup>, </sup>, etc.
_TAG_RE = re.compile(r"</?[a-zA-Z][a-zA-Z0-9]*>")


def strip_tags(text: str) -> str:
    """Remove all inline HTML tags from *text*."""
    return _TAG_RE.sub("", text)


def normalize_unicode(text: str) -> str:
    """Apply NFC normalization so combining diacritics match precomposed forms."""
    return unicodedata.normalize("NFC", text)


def normalize_whitespace(text: str) -> str:
    """Collapse runs of whitespace to a single space and strip."""
    return re.sub(r"\s+", " ", text).strip()


# Punctuation ignored when aligning words for typography metrics only.
_MARKUP_ALIGN_PUNCT_RE = re.compile(r"[,.\:;!?\'\"()\[\]]")

# Remove whitespace immediately before punctuation (eval + markup normalisation).
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.\:;!?\'\"()\[\]])")


def casefold_letters_for_eval(text: str) -> str:
    """Fold letter case for eval comparison only (not flat export).

    Applied in alignment and character metrics so ``VERB`` vs ``verb`` does not
    inflate GCER/WER. Non-letters (digits, IPA, CJK) are unchanged.
    """
    return "".join(ch.casefold() if ch.isalpha() else ch for ch in text)


def normalize_line_text(text: str) -> str:
    """NFC, collapse whitespace, and remove spaces before punctuation.

    Applied to both pred and gold for semantic alignment (TextEdit, GCER, WER)
    and as the first step before typography word parsing.
    """
    text = normalize_unicode(text)
    text = normalize_whitespace(text)
    return _SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)


def normalize_line_for_markup(text: str) -> str:
    """Prepare a tagged line for ``parse_tagged_lines`` (tags preserved).

    Only NFC and whitespace normalization: removing the space before
    punctuation would glue ``рыча́ть (<i>о`` into one word on one line but not
    when the line breaks before ``(``, making markup depend on line breaks.
    """
    return normalize_whitespace(normalize_unicode(text))


def normalize_word_for_markup_align(word: str) -> str:
    """Normalised word surface for typography alignment / similarity.

    Strips punctuation characters used in dictionary typography (``, . : ;``
    etc.) so ``hello.,`` and ``hello`` align as the same slot. Original word
    text and tags are unchanged for TP/FP/FN decisions.
    """
    return _MARKUP_ALIGN_PUNCT_RE.sub("", casefold_letters_for_eval(normalize_unicode(word)))


# ---------------------------------------------------------------------------
# Tagged-word parser
# ---------------------------------------------------------------------------

# Tokenises into tags and non-tag chunks.
_TOKEN_RE = re.compile(r"(</?[a-zA-Z][a-zA-Z0-9]*>)")
_OPEN_RE = re.compile(r"<([a-zA-Z][a-zA-Z0-9]*)>")
_CLOSE_RE = re.compile(r"</([a-zA-Z][a-zA-Z0-9]*)>")

TaggedWord = Tuple[str, FrozenSet[str]]


def _word_tags(chars: List[Tuple[str, FrozenSet[str]]]) -> FrozenSet[str]:
    """Tags covering more than half of a word's letters and digits.

    Punctuation is ignored, so ``<b>DÏM'-E</b>,`` is a bold word.
    """
    scored = [tags for ch, tags in chars if ch.isalnum()]
    counts: dict[str, int] = {}
    for tags in scored:
        for tag in tags:
            counts[tag] = counts.get(tag, 0) + 1
    return frozenset(tag for tag, n in counts.items() if 2 * n > len(scored))


def parse_tagged_lines(lines: Sequence[str]) -> List[List[TaggedWord]]:
    """Parse a document into per-line lists of ``(word, tags)``.

    Formatting is tracked over the whole document, so a tag opened on one line
    and closed on a later one (``<i>He makes his`` / ``voice …</i>``) covers
    both lines. A tag that is never closed is treated as closing at the end of
    its own line, so a forgotten ``</b>`` does not run to the end of the page;
    unmatched closing tags are ignored.

    Words are split on whitespace only, never at tag boundaries, so
    ``<b>DÏ</b><b>M'-E</b>`` is one word. Tokens without letters or digits
    (``(``, ``,``, ``—``) are not words: their formatting carries no content and
    whether they stand apart depends on spacing. A word carries a tag when the
    tag covers more than half of its letters and digits (see ``_word_tags``).
    """
    tokens: List[Tuple[int, str]] = []  # (line number, token)
    for line_no, line in enumerate(lines):
        tokens.extend((line_no, tok) for tok in _TOKEN_RE.split(line) if tok)

    # Pair opening and closing tags across the document; remember the opens
    # that never close.
    open_stacks: dict[str, List[int]] = {}
    matched_close: set[int] = set()
    for pos, (_, tok) in enumerate(tokens):
        if m := _OPEN_RE.fullmatch(tok):
            open_stacks.setdefault(m.group(1).lower(), []).append(pos)
        elif m := _CLOSE_RE.fullmatch(tok):
            stack = open_stacks.get(m.group(1).lower())
            if stack:
                stack.pop()
                matched_close.add(pos)
    unclosed = {pos for stack in open_stacks.values() for pos in stack}

    result: List[List[TaggedWord]] = [[] for _ in lines]
    active: dict[str, int] = {}
    closes_at_line_end: dict[int, List[str]] = {}
    word: List[Tuple[str, FrozenSet[str]]] = []
    current_line = 0

    def flush() -> None:
        if any(ch.isalnum() for ch, _ in word):
            result[current_line].append(("".join(ch for ch, _ in word), _word_tags(word)))
        word.clear()

    def end_line(line_no: int) -> None:
        flush()
        for tag in closes_at_line_end.pop(line_no, []):
            active[tag] -= 1
            if active[tag] <= 0:
                del active[tag]

    for pos, (line_no, tok) in enumerate(tokens):
        while current_line < line_no:
            end_line(current_line)
            current_line += 1
        if m := _OPEN_RE.fullmatch(tok):
            tag = m.group(1).lower()
            active[tag] = active.get(tag, 0) + 1
            if pos in unclosed:
                closes_at_line_end.setdefault(line_no, []).append(tag)
            continue
        if m := _CLOSE_RE.fullmatch(tok):
            tag = m.group(1).lower()
            if pos in matched_close:
                active[tag] -= 1
                if active[tag] <= 0:
                    del active[tag]
            continue
        tags = frozenset(active)
        for ch in tok:
            if ch.isspace():
                flush()
            else:
                word.append((ch, tags))
    while current_line < len(lines):
        end_line(current_line)
        current_line += 1
    return result
