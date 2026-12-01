# Evaluation metrics

This file defines every score that `st2027-eval` reports. The implementation is
in `src/st2027/` and builds on the evaluation code used for the MUDIDI paper
([Setiawan et al., 2026](https://arxiv.org/pdf/2606.09435)). Where it differs,
it is more tolerant of layout differences that do not change the content; see
[Differences from the MUDIDI paper](#differences-from-the-mudidi-paper).

| Track | Metric | Range | Better | Primary |
|---|---|---|---|---|
| Subtask 1 (OCR) | `GCER` grapheme character error rate | 0 – ∞ | lower | yes (CER) |
| | `WER` word error rate | 0 – ∞ | lower | yes |
| | `Markup_F1` bold + italic F1 | 0 – 1 | higher | yes |
| | `ReadOrderError` reading order of lines | 0 – 1 | lower | yes |
| | `TextEdit` mean normalized edit distance per line | 0 – 1 | lower | |
| | `Bold_F1`, `Italic_F1` | 0 – 1 | higher | |
| Subtask 2 and Combined (MDF) | `Entry_F1` entry detection | 0 – 1 | higher | yes |
| | `MDF_Fields_F1` field assignment | 0 – 1 | higher | yes |
| | `ReadOrderError` order of entries | 0 – 1 | lower | yes |
| | `FieldOrderError` order of fields within entries | 0 – 1 | lower | |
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
above 0.7 are rejected.

The reverse case, one predicted line that contains several gold lines (lines
joined by the OCR), is handled after the Hungarian step: each remaining gold
line is attached to a predicted line that contains it. When several predicted
lines contain it, those whose text is already accounted for by their own
matched gold lines are skipped (`KIS` occurs inside `KISEN …`), and among the
rest the gold line goes to the one holding its nearest gold neighbour, so a
short line that occurs twice on a page (`Ef., Böñ.`) goes to the right
predicted line. The result is a list of units:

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

### ReadOrderError

Measures whether lines come out in the reference reading order (see the
reading-order convention in the [README](README.md#stage-1-flat-transcription)).
Matched units are sorted by the position of their first predicted line, and the
gold lines each unit contains are read off in that order. A **break** is a step
from one gold line to a gold line that is not the next matched one:

$$\text{ReadOrderError} = \frac{\text{breaks}}{\text{matched gold lines} - 1}$$

The score counts the places where the reading jumps, not how far it jumps.
For a page with a 2-line header and two 46-line columns:

| Prediction | ReadOrderError |
|---|---|
| right column before the left | 0.022 (2 breaks) |
| one line moved from the top to the bottom | 0.022 |
| header moved to the end | 0.011 |
| lines in random order | ≈ 1 |

Gold lines with no match and extra predicted lines are skipped; they are
penalized by GCER, WER, and TextEdit. If nothing is matched, the score is 1.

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

Each entry has two fingerprints made from its normalized field values, without
markers: the values in written order, and the values **sorted**. Gold and
predicted entries are compared with `difflib.SequenceMatcher.ratio()` on both,
and the higher ratio counts. The sorted fingerprint pairs entries whose fields
are written in a different order (field order is scored separately by
FieldOrderError); the written-order fingerprint keeps pairing entries whose
fields are split differently, such as one field holding a list that the gold
splits into several fields, where sorting scatters the text. Entries are
paired greedily, best match first, one-to-one. Only pairs with similarity
≥ 0.6 are kept, so typos, a missing or extra field, and split or merged
entries still lower the similarity.

* TP: matched entries; FP: unmatched predicted entries; FN: unmatched gold
  entries.
* `Entry_F1` = $2PR/(P+R)$.

Entry F1 rewards splitting the page into the right entries regardless of the
markers chosen and the order of the fields.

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

### ReadOrderError (MDF)

The same break rate as in Stage 1, over entries: the paired gold entries are
listed in the order of their predicted entries, and each step to an entry that
is not the next paired gold entry is a break. Unpaired entries on either side
are skipped (Entry F1 penalizes them). If no entry is paired, the score is 1.

### FieldOrderError

The same break rate inside each paired entry: the aligned gold fields are
listed in the order of their predicted fields. Breaks and steps are summed over
all paired entries of the page. Unaligned fields are skipped (MDF Fields F1
penalizes them). For the 16-field entry `CENTETIA` (`Nahuatl-French`):

| Prediction | breaks | FieldOrderError |
|---|---|---|
| fields in printed order | 0 | 0.000 |
| `\pd` and `\ps` swapped | 3 | 0.200 |
| examples moved before `\pd`, `\ps`, `\gn` moved last | 4 | 0.267 |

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
| ReadOrderError (both stages) | unweighted mean over pages |
| FieldOrderError | total breaks ÷ total steps over all paired entries |

A gold page without a matching submission file is scored as an empty
prediction. In Stage 1, GCER, WER, TextEdit, and ReadOrderError are then 1 and
the markup F1 scores are 0. In Stage 2, Entry F1 and MDF Fields F1 are 0 and
ReadOrderError is 1; FieldOrderError and the field value error rates stay at 0
because they only cover paired entries, so always read them together with the
F1 scores.

## Differences from the MUDIDI paper

The paper's code scored some correct output harshly when its layout differed
from the gold. `st2027-eval` changes the following; all gold files score
perfectly against themselves under both versions.

| Change | Effect |
|---|---|
| Reading order is a break rate, not a Levenshtein distance | Moving a whole column costs about as much as one misplaced line, not as much as a scrambled page. Applies to Stage 1 lines and Stage 2 entries; Stage 2 no longer counts extra entries in the order score (Entry F1 does). |
| Stage 1 read order uses the gold lines a unit actually contains | The paper's code counted every line between the first and last gold line of a unit, counting lines twice when a unit held non-adjacent lines. |
| A leftover gold line contained in several predicted lines goes to the right one | The paper's code took the first predicted line containing it, so joined lines could pair a repeated short line (`Ef., Böñ.`) or a header fragment with the wrong line. |
| Gold lines in a merged unit are joined with spaces when computing TextEdit | The paper's code joined them without a space. |
| A `\lx` line always starts a new MDF entry; a leading byte-order mark is ignored | Valid MDF without blank lines between entries scored 0 in the paper's code. |
| Entries are paired on the higher of the written-order and sorted similarity | Correct entries with a different field order were sometimes not paired at all. Each pair's similarity is at least what the paper's code computed. |
| New `FieldOrderError` | Field order is now scored on its own instead of through entry pairing. |
