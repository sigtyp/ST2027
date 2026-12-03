# SIGTYP 2027 Shared Task: Collaborative Dictionary Digitization

In 2027, SIGTYP is hosting a shared task on digitizing bilingual and
multilingual dictionaries: turning scanned dictionary pages into faithful text
(OCR), and that text into structured lexicon entries in Toolbox
Multi-Dictionary Formatter (MDF) format. The task follows the pipeline and
evaluation of the MUDIDI benchmark
([Setiawan et al., 2026](https://arxiv.org/pdf/2606.09435)).

This repository contains the official evaluation script and the definition of
the submission format. Read the metric definitions in [METRICS.md](METRICS.md).

**Important links**

* [Task description](https://sigtyp.github.io/st2027-dicts.html)
* [Register as a shared task participant](https://docs.google.com/forms/d/e/1FAIpQLSd5Z6I1hdbKfeoIWFWie0ss5c_HyEBDf4n7VxNjiyeN5-YAHQ/viewform)
* [Register a dictionary as a data contributor](https://docs.google.com/forms/d/e/1FAIpQLSed1ZKdp9bxU5o-EKGfktJ1xp42heSXBAX4LkaU8cm9weX6cQ/viewform)
* [Training data: the MUDIDI dataset](https://huggingface.co/datasets/Davidsamuel101/MUDIDI)
* [SIGTYP 2027 workshop](https://sigtyp.github.io/workshop.html)

**Important dates (system participants)**

* now – 12 Feb 2027: participant sign-up
* 1 Dec 2026: training data release
* 5 Feb 2027: test data release
* 15 Feb 2027: system submissions due
* 1 Mar 2027: system description papers due (voluntary)
* 20 Mar 2027: camera-ready papers due
* 9–14 May 2027: workshop at [COLING 2027](https://2027.coling-iccl.org)

## 1 Tasks

You may submit to Subtask 1, Subtask 2, the Combined task, or any combination.

| Track | Input | Output | Primary metrics |
|---|---|---|---|
| Subtask 1: transcription (OCR) | page scan (+ introductory pages, alphabet) | one flat text file per page | GCER, WER, Markup F1, ReadOrderError |
| Subtask 2: dictionary parsing | gold Stage 1 transcription of the page | one MDF file per page | Entry F1, MDF Fields F1, ReadOrderError |
| Combined task | page scan (+ introductory pages, alphabet) | one MDF file per page | Entry F1, MDF Fields F1, ReadOrderError |

Systems are evaluated per dictionary, on a three-page sample of each. After the
evaluation, the results are released as a leaderboard for every system and
dictionary; there is no public leaderboard before the submission deadline. Based
on these results and the organizers' assessment of usability, data contributors
then vote for the system they want to use to digitize their full dictionary; the
organizers assist with the full digitization of public-domain dictionaries.
Systems are also compared on estimated cost and token usage (for API and
subscription models), reproducibility, and ease of use.

## 2 Data

The training data is the MUDIDI dataset on Hugging Face. It is gated: accept
the conditions on the dataset page, then download it:

```console
hf auth login
hf download Davidsamuel101/MUDIDI --repo-type dataset --local-dir MUDIDI
```

Do not re-host the data anywhere it could be crawled, and make sure it does
not end up in model training data you publish.

`MUDIDI/dictionaries/` holds one folder per dictionary (for example
`Efik-English`). Each folder contains:

| Path | Content | Role |
|---|---|---|
| `Dictionary pages/page_X.pdf` | three scanned pages (`page_X.png` in Chukchi-Russian, Circassian-English-Turkish, Evenki-Russian, Nahuatl-French, Yiddish-English) | **input** |
| `Dictionary pages/Intro.pdf` | the dictionary's introduction: how to use it, entry structure, abbreviations (28 of 30 dictionaries; none for Efik-English and Shilluk-English) | optional input |
| `Alphabet list/alphabet.txt` | the source-language alphabet | optional input |
| `dictionary_languages.yaml` | source and target languages, writing systems | optional input |
| `Stage 1 Gold OCR/page_X/page_X_stage1_GOLD_flat.txt` | gold transcription | **Subtask 1 reference**, Subtask 2 input |
| `Stage 1 Gold OCR/page_X/page_X_stage1_GOLD.tsv` | the transcription with the printed column of each line (`header`, `left`, `right`, …); for the Circassian-English-Turkish table it lists the cells column by column, while the flat file has one line per table row | not evaluated |
| `Stage 1 Gold OCR/page_X/page_X_lang.json` | language/script spans of the gold text | not evaluated |
| `Stage 2 Gold Cheat Sheet/mdf_parsing_guide.json` | the dictionary's MDF markers, parsing rules, and abbreviations, derived from its introduction | optional input |
| `Stage 2 MDF file/page_X/page_X.mdf.txt` | gold MDF | **Subtask 2 / Combined reference** |
| `Stage 2 MDF file/page_X/page_X_mdf_lang_projection.json` | auxiliary | not evaluated |

The current release has 30 dictionaries with three Stage 1 gold pages each and
gold MDF for one page in ten of them. More Stage 2 pages are being added. MUDIDI
is for development, training and fine-tuning only; it is not used for the final
evaluation.

**Test data.** The test set is new dictionary samples, annotated in the same
layout, with Stage 1 and MDF gold for all three pages. It is released in two
phases:

1. the page scans and the dictionary introductions, for Subtask 1 and the
   Combined task;
2. after the submissions for Subtask 1 and the Combined task close, the gold
   Stage 1 transcriptions of the test pages, as input for Subtask 2.

The MDF gold stays with the organizers, who use the gold files to score the
submissions. The dates of the second phase will be announced.

## 3 Output format

### Stage 1: flat transcription

One UTF-8 plain-text file per page. **One printed line per text line.**
Lines are aligned to gold lines, so keep the printed line breaks; joining or
splitting lines costs little, but the closer the lines are to the print, the
more reliable the alignment.

* **Reading order.** Header lines (running heads, page numbers) first, then the
  body, then footer lines. In a multi-column layout, the body is column-major:
  the whole first column top to bottom, then the next column (Punjabi-English
  has three such columns). When the columns form rows of one entry (for
  example a headword on the left and its gloss on the right), order the lines
  row by row instead, left to right within a row, as a reader would follow one
  entry.
* **Tables.** When the page is a table whose columns are parts of one entry
  (Circassian-English-Turkish: English, Circassian, Turkish), write one line per
  table row: join the lines of a wrapped cell with a space (a line-end hyphen
  stays, with no space after it) and separate the cells, left to right, with
  ` | ` (space, vertical bar, space). The bar is not printed; it marks the cell
  boundary.
* **Mixed scripts.** Write the parts of a line in the order they appear on the
  page from left to right, and each right-to-left word (Hebrew, Arabic or Syriac
  script) in its normal typed order. Do not move the headword to the front: in
  Yiddish-English the English gloss is printed left of the Yiddish headword and
  comes first.
* **Text.** Transcribe exactly what is printed: keep diacritics, punctuation,
  original spelling, and line-end hyphens (`son-` followed by `orous` on the next
  line). Do not correct, expand, or translate. No blank lines.
* **Only what the dictionary prints.** Leave out text added when the book was
  scanned or digitized: library watermarks (`Digitized by Google`,
  `Original from Harvard University`) and browser print headers and footers
  (page title, file path, `7 of 256`, date and time). Printer's marks that are
  part of the printed page, such as signature letters (`D`, `F`) at the foot of
  a page, are transcribed.
* **Rules and pictures.** Horizontal or vertical rules, borders, ornaments and
  illustrations are not text: do not write them as `____` or `----`, and add no
  placeholder such as `[illustration]`. Dashes that stand for words are text and
  are kept (Malay-English prints `———` for a repeated headword).
* **Characters.** Write every character as itself in UTF-8 (`"`, `&`, `<`),
  never as an HTML/XML entity (`&quot;`, `&#34;`) or with CSV-style escaping
  (`""`). The evaluator compares the text as written, so an escaped character
  counts as an error.
* **Markup.** Mark bold with `<b>…</b>` and italic with `<i>…</i>`; tags may
  nest. Other typographic features (small caps, colour, superscripts) may use
  further tags such as `<sup>`, `<sub>`, `<t1>`, `<t2>`. Document what each
  custom tag encodes in your system description. In Subtask 1 only `<b>` and
  `<i>` are scored, and every tag is removed before the text metrics are
  computed. Keeping the other features can still pay off in the Combined task,
  where typography often signals the MDF field (a headword in bold, an example
  in italics).

Example (`Efik-English`, page 13): running head, key line, then the first
column.

```text
DIM 4 DUT
Art; Äll.—Met; Thëre.—Ravine; Bid.—Ñ=ng.
<b>DÏM'-E</b>, <i>v.</i>, <b>DUM'-E</b>, <i>v. tr.</i> To make
sonorous, big, as the voice.
Odïme uyu ke itöñ, <i>He makes his</i>
<i>voice big in his throat.</i>
```

Example of a table (`Circassian-English-Turkish`, page 1, lines 1–3 and 10). The
English cell of the last row is printed on three lines
(`Accommodate, v.a.` / `(one's self to cir-` / `cumstances)`):

```text
<b>ENGLISH.</b> | <b>CIRCASSIAN.</b> | <b>TURKISH.</b>
<b>Able</b>, <i>a.</i> (apt, fit) | <b>وِشْطِه</b> wéshté | الملو
<b>Able</b>, <i>v.n.</i> to be able | <b>پْسِی شوُنِه</b> psee shooney | ایده بلمك
<b>Accommodate</b>, <i>v.a.</i> (one's self to cir-cumstances) | <b>یِه زِگِه</b> yeyzeyghey | یقشمق
```

Example of a mixed-script line (`Yiddish-English`, page 41, line 4), printed as
`to shove.   va. אונטעררוקען` with the headword on the right:

```text
to shove. <i>va.</i> <b>אונטעררוקען</b>
```

### Stage 2: MDF

One UTF-8 plain-text file per page in Toolbox standard format:

* one field per line, `\marker value`;
* one entry per block, entries separated by a blank line; an entry normally
  starts with `\lx`;
* a line without a leading `\marker` continues the field above it;
* characters are written as themselves in UTF-8, as in Stage 1 (no entities or
  escaping);
* a value is copied as printed, abbreviations included (`\ps v. tr`, not
  `\ps verb transitive`), but without the period that ends it (`v. tr.` →
  `v. tr`, `etc.` → `etc`);
* homonym numbers (`\hm`) are Arabic digits, also where the dictionary prints
  Roman numerals (`DI-ÖK'-HÖ, III.` → `\hm 3`);
* running heads and page numbers are not part of the MDF.

`st2027-check-mdf` (installed with the evaluator, see section 5) checks MDF
files against these rules: final periods, entities, `\hm` digits, blocks other
than the first that do not start with `\lx`, and, in the dataset layout,
running heads used as field values. It also warns about non-standard markers,
empty fields and formatting tags. Run it on new gold pages and on your own
output (`st2027-check-mdf my_submission`); it exits with status 1 if it finds
an error.

Use the standard MDF markers (`\lx` headword, `\ps` part of speech, `\ge`
English gloss, `\gn` national-language gloss, `\de` definition, `\sn` sense
number, `\hm` homonym number, `\xv`/`\xe` example and translation, `\cf`
cross-reference, …). In a dictionary with glosses in several languages, `\ge`,
`\gn` and `\gr` hold the English, national-language and further-language
glosses, and `\xe`, `\xn` and `\xr` the matching example translations (see the
Na example below). A definition marker counts as the gloss marker of the same
language (`\de` = `\ge`, `\dn` = `\gn`, `\dr` = `\gr`). The dictionary's
`mdf_parsing_guide.json` describes its markers and how to recognize them; it is
a guide, not a complete list, and the gold may use further standard markers
(for example `\sn`, `\se`, `\ue`). Formatting tags are not needed in MDF values;
`<b>` and `<i>` are ignored when scoring.

The SIL
[MDF reference manual](https://s3.amazonaws.com/downloads.sil.org/legacy/shoebox/MDF_2000.pdf)
defines every standard marker and how markers group within an entry (parts of
speech, senses, subentries, examples). The MUDIDI pipeline adds the relevant
part of it to its parsing prompt
([extracted text](https://github.com/naarm-nlp/mudidi/blob/main/src/mudidi/assets/prompts/stage_2/pass_1/mdf_reference_manual.txt)),
and in the MUDIDI paper it improved MDF field assignment for some models.
LLM-based systems for Subtask 2 and the Combined task may find it useful too.

**Page boundaries.** Each page is parsed on its own and contains exactly the
text printed on that page. An entry cut by the page break appears on both
pages: the part printed on page *n* (stopping where the page stops) and the
remainder on page *n + 1*. The remainder at the top of a page forms its own
block, with no `\lx`, starting with the marker of the field it belongs to (in the
gold `Nahuatl-French/page_74`, the first block starts with `\gn`). See the
[MUDIDI page-boundary rules](https://github.com/naarm-nlp/mudidi/blob/main/src/mudidi/assets/prompts/stage_2/pass_2/page_boundary_rules.txt)
for details.

Example (`Efik-English`, page 13):

```text
\lx DÏM'-E
\ps v
\va DUM'-E
\ps v. tr
\ge To make sonorous, big, as the voice
\xv Odïme uyu ke itöñ
\xe He makes his voice big in his throat

\lx DÏM'-E
\ps v. intr
\ge To resound, be sonorous, noisy
```

Example with glosses in three languages (`Na-English-Chinese-French`, page 19):

```text
\lx ɑ˩˧
\ph ɑ˩˥
\lc oq
\ps NOUN
\np Tone: LM
\ge Goose
\gn 鹅
\gr Oie
\xv (Phonological elicitation)ɑ˩ dzɯ˥-ze˩ …
\xe has eaten (a/the) goose
\xn 吃了鹅
\xr …a mangé (une) oie
```

## 4 Submission layout

Name each dictionary folder exactly as in the dataset and each file after its
input page (`page_13.pdf` or `page_13.png` → `page_13`):

```text
<team>_<system>/
├── Efik-English/
│   ├── stage1/
│   │   ├── page_13.txt
│   │   ├── page_25.txt
│   │   └── page_32.txt
│   ├── stage2/            # Subtask 2: parsed from the gold Stage 1 text
│   │   └── page_13.mdf.txt
│   └── combined/          # Combined task: produced from the page scan
│       └── page_13.mdf.txt
└── Chukchi-Russian/
    └── …
```

Include only the tracks you participate in. Within a track, a page that has
gold but no file is scored as an empty prediction (the worst score), and files
that match no gold page are reported and ignored. Run `st2027-eval` on your
submission folder before submitting to check names and coverage.

Submissions are made through a Google form, which also asks for further
information about your system. The form is not open yet; its link will be added
here when it opens.

## 5 Evaluation

Install the evaluator (Python ≥ 3.10):

```console
git clone https://github.com/sigtyp/ST2027.git
cd ST2027
pip install -e .
```

Score a submission against the gold data. `--gold` accepts the dataset root or
its `dictionaries/` folder:

```console
st2027-eval stage1   --gold MUDIDI --pred my_submission --output-dir results/
st2027-eval stage2   --gold MUDIDI --pred my_submission --output-dir results/
st2027-eval combined --gold MUDIDI --pred my_submission --output-dir results/
```

The terminal shows one row per dictionary plus an `__overall__` row. With
`--output-dir` the script also writes:

* `<track>_pages.csv`: every metric for every page;
* `<track>_dictionaries.csv`: every metric per dictionary, plus `__overall__`;
* `<track>_report.json`: all scores with the underlying counts (edits, TP/FP/FN,
  matched/missing/extra lines, MDF marker confusions, missing and extra
  headwords) for error analysis.

To evaluate a subset of dictionaries, add `--dictionaries Efik-English
Chukchi-Russian`. To score one file during development, pass two files:

```console
st2027-eval stage1 \
  --gold "MUDIDI/dictionaries/Efik-English/Stage 1 Gold OCR/page_13/page_13_stage1_GOLD_flat.txt" \
  --pred my_submission/Efik-English/stage1/page_13.txt
```

[METRICS.md](METRICS.md) defines each metric, its normalization, and how
pages are pooled into dictionary and overall scores.

## 6 Changes from the original MUDIDI evaluation

ST2027 starts from the MUDIDI paper's tasks, data and scoring. The evaluator
was then made tolerant of layout differences that do not change the content,
and the data and format rules were made consistent. Scores are therefore not
comparable with the paper's tables. [METRICS.md](METRICS.md#differences-from-the-mudidi-paper)
lists every change with its measured effect; the main ones are:

| | MUDIDI paper | ST2027 | Why |
|---|---|---|---|
| Reading order | `ReadOrderEdit`: OmniDocBench's normalized edit distance between gold and predicted line sequences | `ReadOrderError`: 1 − edge accuracy, the share of lines not followed by their gold successor, over the lines found in the gold | A swapped column scored 0.98, like a random page (0.99); a correctly ordered but re-wrapped page 0.31; a half-missing page 0.41. Now 0.02, 0 and 0, while random and reversed pages score 1 |
| Stage 1 text alignment | line by line | the best of line, whole-page and reordered whole-page alignment | A page re-wrapped at another width scored GCER 0.41–0.75; now 0 |
| Joined, split and extra lines | a shifted line break cost the words twice; predicted lines left over after pairing were dropped | neighbouring lines with shifted breaks are merged; every unmatched predicted line counts | Line breaks cost nothing, and appended junk is no longer free |
| Markup F1 | tags parsed line by line | tags parsed over the whole page; F1 = 1 when neither side has markup | A tag spanning a line break, or a page without bold/italic, no longer loses credit |
| MDF entries | split at blank lines only | also split at every `\lx`; a leading byte-order mark is ignored | Valid MDF without blank lines between entries scored 0 |
| MDF field matching | case-sensitive; entries paired in written field order; `\ge`/`\de` and `\gn`/`\dn` equivalent | values compared case-insensitively; entries paired on the better of written and sorted order; `\gr`/`\dr` also equivalent | `APO`/`apo` were different fields; reordered fields could break entry pairing; following a parsing guide's `\dr` lost credit |
| Field order | not measured | `FieldOrderError`, reported separately | A different field order no longer costs Entry F1 or MDF Fields F1 |
| Gold data | MUDIDI v1.0.0 | MUDIDI [v1.1.0](https://huggingface.co/datasets/Davidsamuel101/MUDIDI#changelog): malformed tags, scan watermarks, MDF final periods and some Syriac lines corrected; dictionary introductions added | The gold follows the format rules in section 3 |
| Format rules | described in the paper | stated in section 3 with real examples (tables, mixed scripts, scan additions, MDF values), checked by `st2027-check-mdf` | Ambiguous cases were scored inconsistently |
| Test data | the MUDIDI pages | new dictionary samples, released in two phases; MUDIDI is for training | Systems are evaluated on unseen dictionaries |

## 7 Participation

Besides predictions, submit your system (for example as a GitHub repository)
with all dependencies listed and instructions to run it, so that data
contributors can use it on their full dictionaries. External resources are
allowed if they are openly available; cite them and describe them in your
system description.

## Organizers

Doreen Osmelak, David Setiawan, Charles Kemp, Luuk Suurmeijer, Andreas
Shcherbakov, Terry Regier, Nick Thieberger, Ryan Cotterell, Ekaterina Vylomova.

Questions: open an issue in this repository, or contact
[Ekaterina Vylomova](mailto:vylomovae@unimelb.edu.au) and
[Doreen Osmelak](mailto:dosmelak@student.unimelb.edu.au).
