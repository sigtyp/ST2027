# Evaluation metrics

This file defines every score that `st2027-eval` reports. The implementation is
in `src/st2027/` and follows the evaluation code used for the MUDIDI paper
([Setiawan et al., 2026](https://arxiv.org/pdf/2606.09435)). It differs in one
place, MDF parsing (see [Parsing](#parsing)).

| Track | Metric | Range | Better | Primary |
|---|---|---|---|---|
| Subtask 1 (OCR) | `GCER` grapheme character error rate | 0 – ∞ | lower | yes (CER) |
| | `WER` word error rate | 0 – ∞ | lower | yes |
| | `Markup_F1` bold + italic F1 | 0 – 1 | higher | yes |
| | `ReadOrderEdit` | 0 – 1 | lower | yes |
| | `TextEdit` mean normalized edit distance per line | 0 – 1 | lower | |
| | `Bold_F1`, `Italic_F1` | 0 – 1 | higher | |
| Subtask 2 and Combined (MDF) | `Entry_F1` entry detection | 0 – 1 | higher | yes |
| | `MDF_Fields_F1` field assignment | 0 – 1 | higher | yes |
| | `ReadOrderEdit` | 0 – 1 | lower | yes |
| | `Entry_P`, `Entry_R`, `MDF_Fields_P`, `MDF_Fields_R` | 0 – 1 | higher | |
| | `Field_Value_GCER`, `Field_Value_WER` | 0 – ∞ | lower | |
| | `Headword_GCER`, `Gloss_GCER` | 0 – ∞ | lower | |

Primary metrics are the ones listed on the
[task page](https://sigtyp.github.io/st2027-dicts.html). Error rates can exceed 1
when a system outputs much more text than the page contains.

Systems are also compared on cost, token usage, reproducibility, and ease of
use. Those are assessed by the organizers and are not computed by this script.

## Subtask 1: transcription (OCR)

Input: one predicted flat transcription per page. Reference:
`*_stage1_GOLD_flat.txt`. Every line of the file is one unit, so line breaks
matter.

### Normalization

Before any comparison, each line is:

1. stripped of all inline tags (`<b>`, `<i>`, `<sup>`, `<t1>`, and any other
   `<tag>`/`</tag>`), for every metric except markup F1;
2. Unicode NFC-normalized;
3. whitespace-collapsed (runs of spaces and tabs become one space; leading and
   trailing space is removed), and any space before `, . : ; ! ? ' " ( ) [ ]`
   is deleted;
4. case-folded for letters only (`VERB` and `verb` are equal; digits, IPA, CJK
   and other non-letters are unchanged).

Diacritics, punctuation, and hyphens are not removed and are scored. A line-end
hyphen printed in the source (`son-` / `orous`) should be kept as printed.

### Line alignment

Predicted lines are matched to gold lines with OmniDocBench's *quick_match*
(Adjacency Search Match). Costs are grapheme-level normalized edit distances
(NED). The Hungarian algorithm finds the best one-to-one matching, and
consecutive predicted lines are merged when together they match one gold line
better than separately (a gold line split in two by the OCR). Matches with NED
above 0.7 are rejected. The result is a list of units:

* a matched pair (one or more gold lines with one or more predicted lines),
* a missing gold line (nothing predicted for it), or
* an extra predicted line (no gold counterpart).

TextEdit, GCER, WER, and markup F1 are computed over these units.

### GCER

Grapheme Character Error Rate. Text is split into Unicode extended grapheme
clusters (UAX #29), so a base letter with combining marks, or an Indic
consonant cluster, counts as one symbol.

$$\text{GCER} = \frac{\sum_{\text{units}} \text{Levenshtein}(\text{pred graphemes}, \text{gold graphemes})}{\sum_{\text{units}} |\text{gold graphemes}|}$$

A missing gold line costs all of its graphemes; an extra predicted line costs
all of its graphemes as insertions.

### WER

Word Error Rate computed with `jiwer` over the same units. Words are
whitespace-separated tokens after normalization, so punctuation attached to a
word is part of the word.

$$\text{WER} = \frac{S + D + I}{\text{gold words}}$$

### TextEdit

Mean of the per-unit grapheme NED,
$\text{Levenshtein}(p, g) / \max(|p|, |g|)$. Missing and extra lines count as 1.0.

### Markup F1 (bold / italic)

Only `<b>` and `<i>` are scored. Tags may nest (`<b><i>x</i></b>` makes `x` both
bold and italic). Other tags (`<sup>`, `<sub>`, `<span>`, `<t1>`, …) are allowed
but neither rewarded nor penalized.

Within each matched unit, words are aligned with `difflib.SequenceMatcher`
on a lowercase, punctuation-free key; replaced words are paired only if their
character similarity is at least 0.5. For each tag and each aligned word:

| gold has tag | prediction has tag | count |
|---|---|---|
| yes | yes | TP |
| yes | no (or word missing) | FN |
| no | yes (or extra word) | FP |

`Bold_F1` and `Italic_F1` use that tag's counts; `Markup_F1` uses the pooled
bold + italic counts. Words in missing gold lines count as FN; words in extra
predicted lines count as FP.

### ReadOrderEdit

Measures whether lines come out in the reference reading order (see the
reading-order convention in the [README](README.md#stage-1-flat-transcription)).
Gold lines are numbered `0 … n-1`. Matched units are sorted by the position of
their first predicted line, and the gold indices they cover are read off in
that order:

$$\text{ReadOrderEdit} = \frac{\text{Levenshtein}([0, \dots, n-1],\ \text{predicted order})}{\max(n, |\text{predicted order}|)}$$

Gold lines with no match are missing from the predicted order and count as
deletions. Extra predicted lines do not affect this metric; they are penalized
by GCER, WER, and TextEdit.

## Subtask 2 and Combined task: MDF parsing

Input: one predicted MDF file per page. Reference: `<page>.mdf.txt`. Both
tracks use the same metrics. They differ in what the system receives (the gold
Stage 1 transcription for Subtask 2, the page PDF for the Combined task).

### Parsing

* An entry (record) ends at a blank line and also before every `\lx` line, so
  entries written one after another without a blank line are still separate
  entries, as in Toolbox. A `\lx` line therefore always starts a new entry.
  (The MUDIDI paper split entries at blank lines only.)
* A byte-order mark at the start of a file (Stage 1 or Stage 2) is ignored.
* A field is a line `\marker value`, where the marker is ASCII letters, digits,
  `_`, or `-`, followed by whitespace. A field with an empty value is ignored.
* A non-blank line that does not start with `\` continues the previous field
  and is joined to its value with a space.

### Value normalization

Field values are NFC-normalized, lowercased, stripped of `<b>`/`<i>` tags, and
whitespace-collapsed. Commas become semicolons, so `a, b` and `a; b` are equal.
Three look-alike characters are folded to Cyrillic (`B`→`В`, `p`→`р`, `ə`→`ә`) so
that Latin/Cyrillic homoglyph confusions are not scored.

### Entry alignment and Entry F1

Each entry's fingerprint is the concatenation of its normalized field values in
order, without markers. Gold and predicted entries are paired greedily,
best match first, one-to-one, using `difflib.SequenceMatcher.ratio()` between
fingerprints. Only pairs with ratio ≥ 0.6 are kept.

* TP: matched entries; FP: unmatched predicted entries; FN: unmatched gold
  entries.
* `Entry_F1` = $2PR/(P+R)$.

Entry F1 rewards splitting the page into the right entries regardless of the
markers chosen.

### Field alignment and MDF Fields F1

Within each matched entry pair, field lines are paired greedily by value
similarity (ratio ≥ 0.7, one-to-one). Then:

| case | count |
|---|---|
| aligned field, same marker (or an equivalent one) | TP |
| aligned field, different marker | FP + FN |
| gold field with no aligned prediction | FN |
| predicted field with no aligned gold | FP |
| every field of an unmatched gold entry | FN |
| every field of an unmatched predicted entry | FP |

Equivalent markers: `\gn` ≡ `\dn` and `\ge` ≡ `\de`. All other markers must
match exactly. `MDF_Fields_F1` is the F1 of these counts.

### ReadOrderEdit (MDF)

Gold entries are numbered `0 … n-1`. Each predicted entry, in file order, is
replaced by the index of its matched gold entry; an unmatched predicted entry
gets a new index that matches nothing.

$$\text{ReadOrderEdit} = \frac{\text{Levenshtein}([0, \dots, n-1],\ \text{predicted sequence})}{\max(n_\text{gold}, n_\text{pred})}$$

Unlike Stage 1, extra predicted entries are penalized here.

### Field value error rates

GCER and WER (as in Stage 1) over the normalized values of aligned field pairs
only:

* `Field_Value_GCER` / `Field_Value_WER`: all aligned fields;
* `Headword_GCER`: fields whose gold marker is `\lx` or `\lc`;
* `Gloss_GCER`: gold markers `\gn \ge \gr \de \ue \un \xn \xr \xe`.

They measure whether the parser changed the text. Unaligned fields are already
penalized by the F1 scores and are not included.

## Aggregation

Scores are computed per page, per dictionary (all of that dictionary's pages),
and overall (all pages of all evaluated dictionaries). Pages are pooled as in
the MUDIDI paper:

| Metric | Pooling |
|---|---|
| GCER, WER, Field/Headword/Gloss GCER | total edits ÷ total gold graphemes (or words) |
| TextEdit | mean over all alignment units |
| Markup F1, Bold F1, Italic F1 | F1 of the summed TP/FP/FN |
| Entry F1, MDF Fields F1 | F1 of the summed TP/FP/FN |
| ReadOrderEdit (both stages) | unweighted mean over pages |

A gold page without a matching submission file is scored as an empty
prediction. In Stage 1, GCER, WER, TextEdit, and ReadOrderEdit are then 1 and
the markup F1 scores are 0. In Stage 2, Entry F1 and MDF Fields F1 are 0 and
ReadOrderEdit is 1; the field value error rates stay at 0 because they only
cover aligned fields, so always read them together with the F1 scores.
