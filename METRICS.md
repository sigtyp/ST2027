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
`*_stage1_GOLD_flat.txt`. Every line of the file is one unit for the line
alignment, but content scores do not depend on where lines break (see
[Content alignment](#content-alignment)).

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
predicted line.

Finally, two neighbouring units are merged when their gold lines are
consecutive, their predicted lines are consecutive, and the joined texts match
with fewer edits and a normalized error no higher than either unit's. This
handles a line break that falls one or two words earlier or later than in the
gold. Every predicted line not paired with gold is kept as an extra line. The
result is a list of units:

* a matched pair (one or more gold lines with one or more predicted lines),
* a missing gold line (nothing predicted for it), or
* an extra predicted line (no gold counterpart).

### Content alignment

Content metrics (TextEdit, GCER, WER, markup F1) are computed on whichever of
three alignments of the predicted text to the gold text has the fewest
grapheme edits:

1. `lines`: the line units above;
2. `page`: all predicted text against all gold text, in predicted order,
   independent of where lines break (a page re-wrapped at another width);
3. `page_reordered`: the same, with predicted lines sorted by where they occur
   in the gold text (fuzzy substring match with `rapidfuzz`), independent of
   moved blocks such as a swapped column, also when re-wrapped.

Each is a valid way of matching the predicted text to the gold text, so each
edit count is an upper bound of the true number of text errors and the
minimum cannot fall below it. The JSON report records the alignment used
(`content_alignment`). The reading order is measured separately and does not
depend on which alignment won.

### GCER

Grapheme Character Error Rate. Text is split into Unicode extended grapheme
clusters (UAX #29), so a base letter with combining marks, or an Indic
consonant cluster, counts as one symbol.

$$\text{GCER} = \frac{\sum_{\text{units}} \text{Levenshtein}(\text{pred graphemes}, \text{gold graphemes})}{\sum_{\text{units}} |\text{gold graphemes}|}$$

A missing gold line costs all of its graphemes; an extra predicted line costs
all of its graphemes as insertions. If the gold has no text, the denominator
is 1, so every predicted grapheme counts (the same applies to WER and the
pooled rates).

### WER

Word Error Rate computed with `jiwer` over the same units. Words are
whitespace-separated tokens after normalization, so punctuation attached to a
word is part of the word.

$$\text{WER} = \frac{S + D + I}{\text{gold words}}$$

### TextEdit

Mean of the per-unit grapheme NED,
$\text{Levenshtein}(p, g) / \max(|p|, |g|)$, computed on the same final texts as
GCER. Missing and extra lines count as 1.0. With a `page` alignment the page is
one unit.

### Markup F1 (bold / italic)

Only `<b>` and `<i>` are scored. Tags may nest (`<b><i>x</i></b>` makes `x` both
bold and italic). Other tags (`<sup>`, `<sub>`, `<span>`, `<t1>`, …) are allowed
but neither rewarded nor penalized.

Each document (gold and prediction) is parsed once, so formatting carries
across line breaks: `<i>He makes his` / `voice big</i>` covers both lines, the
same as closing and reopening the tag. A tag that is never closed ends at the
end of its own line, so a forgotten `</b>` does not run on. Words are split on
whitespace only, never at tags, so `<b>DÏ</b><b>M'-E</b>` is one bold word, and
only NFC and whitespace are normalized, so a word's boundaries do not depend
on where lines break. Tokens without letters or digits (`(`, `,`, `—`) are not
words. A word carries a tag when the tag covers more than half of its letters
and digits (punctuation is ignored, so `<b>DÏM'-E</b>,` is a bold word).

Within each unit of the content alignment, words are aligned with
`difflib.SequenceMatcher` on a lowercase, punctuation-free key; replaced words
are paired only if their character similarity is at least 0.5. For each tag and
each aligned word:

| gold has tag | prediction has tag | count |
|---|---|---|
| yes | yes | TP |
| yes | no (or word missing) | FN |
| no | yes (or extra word) | FP |

`Bold_F1` and `Italic_F1` use that tag's counts; `Markup_F1` uses the pooled
bold + italic counts. Words in missing gold lines count as FN; words in extra
predicted lines count as FP. Precision with no predicted tags and recall with no
gold tags are 1, so a page without bold or italic scores Markup F1 = 1 when the
prediction adds none either (the same convention applies to all F1 scores).

### ReadOrderError

Measures whether the text comes out in the reference reading order (see the
reading-order convention in the [README](README.md#stage-1-flat-transcription)).

Each predicted line is located in the gold text with a fuzzy substring match
(`rapidfuzz`, at least 60% similar; lines under 5 characters are not
located). Text that occurs several times on the page goes to the nearest
near-best occurrence after the previous line, so repeated phrases do not
create false jumps. A located line counts only if it covers gold characters
that no earlier line covered: a line split into pieces gives consecutive
positions, and text that repeats already covered gold is skipped. The counted
lines, in predicted order, give a sequence of gold positions.

ReadOrderError is **1 − edge accuracy**, as in
[Reading Order Inference for Complex Document Layouts](https://arxiv.org/abs/2607.01018)
(2026): edge accuracy is the share of lines followed by their gold successor
(the next line in the prediction is the next line in the gold), so its
complement is the rate of **jumps** to a line that is not the next one:

$$\text{ReadOrderError} = 1 - \text{edge accuracy} = \frac{\text{jumps}}{\text{locatable gold lines} - 1}$$

Locatable gold lines are those of at least 5 characters. Unlike that paper, a
missing gold line does not break an edge: the successor is the next gold line
found in the prediction, because missing text is already penalized by GCER and
WER. Jumps are divided by gold lines, not predicted lines, so splitting lines,
adding empty lines, or repeating gold text cannot dilute the error. For
comparison, the MUDIDI paper's ReadOrderEdit is OmniDocBench's normalized edit
distance between the gold and predicted line sequences.

Moving a whole block costs only the jumps at its borders. Every line that is
not followed by its gold successor costs one jump, however close it is to its
place: swapping neighbours throughout a page, or reading each row of a
two-cell layout in the opposite direction, scores like a random order. For a
page with a 2-line header and two 46-line columns (`Efik-English/page_13`):

| Prediction | ReadOrderError |
|---|---|
| same text, re-wrapped at another width | 0.000 |
| first half only (rest missing) | 0.000 |
| header moved to the end | 0.011 |
| right column before the left | 0.022 |
| one line moved from the top to the bottom | 0.022 |
| two neighbouring lines swapped | 0.032 |
| every pair of neighbouring lines swapped | 1.00 |
| columns interleaved line by line (left 1, right 1, left 2, …) | 0.98 |
| lines in random order | 1.00 |
| lines reversed | 1.00 |

Missing gold lines and lines that cannot be located are skipped; they are
penalized by GCER, WER, and TextEdit. If no line can be located, the score
is 1. A gold page with fewer than two lines of at least 5 characters has no
observable order and scores 0.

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
* A field is a line `\marker value`: a backslash, the marker (any non-space
  characters), whitespace, and the value. A malformed marker (`\??? text`) is
  therefore kept and scored as a field, not dropped.
* A non-blank line that does not start with `\` continues the previous field
  and is joined to its value with a space. A marker on its own line takes its
  value from the continuation lines that follow. A field with no value is
  ignored.

### Value normalization

Field values are NFC-normalized, lowercased, stripped of `<b>`/`<i>` tags, and
whitespace-collapsed. Commas become semicolons, so `a, b` and `a; b` are equal.
After lowercasing, three Latin letters are folded to their Cyrillic look-alikes
(`b`→`в`, `p`→`р`, `ə`→`ә`, covering `B`/`В`, `P`/`Р`, `Ə`/`Ә`), so
Latin/Cyrillic homoglyph confusions and case differences are not scored.
Punctuation at the end of a value (`.` `,` `;` `:` and the full-width `。`
`，` `；` `：`) is removed, so `v. tr` and `v. tr.` are equal: the SIL MDF manual
leaves it off data fields, because MDF adds it when printing, and keeps it in
free-form fields such as examples and notes. Punctuation inside a value is
still compared (`v. tr` and `v tr` differ). The normalized values are used for
entry fingerprints, field alignment and the field value error rates.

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
similarity (ratio ≥ 0.7, one-to-one). When several pairs are equally similar
(identical values such as `\hm 2` and `\sn 2`), pairs with the same marker are
taken first, so reordered fields keep their markers. Then:

| case | count |
|---|---|
| aligned field, same marker (or an equivalent one) | TP |
| aligned field, different marker | FP + FN |
| gold field with no aligned prediction | FN |
| predicted field with no aligned gold | FP |
| every field of an unmatched gold entry | FN |
| every field of an unmatched predicted entry | FP |

Equivalent markers: `\gn` ≡ `\dn`, `\ge` ≡ `\de` and `\gr` ≡ `\dr` (gloss or
definition in the national, English or regional language). All other markers
must match exactly. `MDF_Fields_F1` is the F1 of these counts.

### ReadOrderError (MDF)

The same measure as in Stage 1 (1 − edge accuracy), over entries: the paired
gold entries are listed in the order of their predicted entries, and the jumps
are divided by the number of paired entries minus one. Unpaired entries on
either side are skipped (Entry F1 penalizes them). If no entry is paired, the
score is 1.

### FieldOrderError

The same measure inside each paired entry: the aligned gold fields are listed
in the order of their predicted fields. Jumps and steps are summed over all
paired entries of the page. Unaligned fields are skipped (MDF Fields F1
penalizes them). For the 16-field entry `CENTETIA` (`Nahuatl-French`):

| Prediction | jumps | FieldOrderError |
|---|---|---|
| fields in printed order | 0 / 15 | 0.000 |
| `\pd` and `\ps` swapped | 3 / 15 | 0.200 |
| examples moved before `\pd`, `\ps`, `\gn` moved last | 4 / 15 | 0.267 |
| all fields after `\lx` reversed | 15 / 15 | 1.000 |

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
| FieldOrderError | jumps ÷ steps, summed over all paired entries |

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
| Reading order is 1 − edge accuracy (the share of jumps), not OmniDocBench's normalized edit distance | Moving a whole column costs only the jumps at its borders (0.022 instead of 0.98, which was about as much as a random order); local disorder, interleaved columns, a scrambled or a reversed order cost about 1. Applies to Stage 1 lines, Stage 2 entries and fields; Stage 2 no longer counts extra entries in the order score (Entry F1 does). |
| Stage 1 reading order comes from where each predicted line occurs in the gold text, counting only lines that cover gold not yet covered | It no longer depends on how the line alignment grouped lines or which content alignment won, and splitting, padding or repeating lines cannot lower it. |
| A leftover gold line attaches only to a predicted line with text not yet accounted for, preferring the one holding its neighbour | The paper's code took the first predicted line containing it, so joined lines could pair a repeated short line (`Ef., Böñ.`) or a header fragment with the wrong line, and a truncated page showed order errors. |
| TextEdit is computed from the same final texts as GCER | The paper's code used a value from before normalization, so identical texts could show TextEdit > 0. |
| A `\lx` line always starts a new MDF entry; a leading byte-order mark is ignored | Valid MDF without blank lines between entries scored 0 in the paper's code. |
| Entries are paired on the higher of the written-order and sorted similarity | Correct entries with a different field order were sometimes not paired at all. Each pair's similarity is at least what the paper's code computed. |
| New `FieldOrderError` | Field order is now scored on its own instead of through entry pairing. |
| Stage 1 content metrics use the best of line, whole-page, and reordered whole-page alignments | A page re-wrapped at another width scored GCER 0.41–0.75 in the paper's code; it now scores 0, also when columns are swapped as well. |
| Neighbouring line units with shifted breaks are merged | A line break one word off no longer costs those words twice. |
| Every unmatched predicted line is counted | The paper's code dropped predicted lines left over after pairing unmatched lines, so appended junk could cost nothing. |
| Markup is parsed per document, words split on whitespace only, punctuation-only tokens ignored | Tags spanning a line break, adjacent same-style fragments inside a word (`<b>DÏ</b><b>M'-E</b>`), and a line break before `(` no longer change markup credit. |
| MDF values are lowercased before homoglyph folding | `APO`/`apo` and `PREP`/`prep` compared unequal in the paper's code. |
| Punctuation at the end of an MDF value is ignored | `\ps v. tr` and `\ps v. tr.` compared unequal in the paper's code, although the MDF manual leaves final punctuation off data fields and keeps it in free-form fields. |
| Equal-value MDF fields pair by marker first | Swapping `\hm 2` and `\sn 2` cost MDF Fields F1 in the paper's code; it now costs FieldOrderError. |
| Precision and recall are 1 when there is nothing to count | A page without bold or italic scored Markup F1 = 0 against a perfect prediction. |
| Any `\` + non-space characters is an MDF marker; a marker-only line takes its wrapped value | A malformed line such as `\??? text` was silently dropped, and a marker on its own line lost its value. |
| Lines that cannot be placed in the gold text do not count for reading order | Padding a reversed page with empty lines could lower its order error. |
| GCER and WER count insertions against an empty gold text; word edits come from jiwer's counts | Text predicted for a page without gold text scored GCER 0. |
| quick_match segments each line into graphemes once | The paper's code re-segmented every substring window; degenerate outputs took up to 190 s per page, now under 10 s. |
