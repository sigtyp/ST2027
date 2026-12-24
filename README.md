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
on these results and our assessment of usability, data contributors then vote
for the system they want to use to digitize their full dictionary; we assist
with the full digitization of public-domain dictionaries.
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

We keep the MDF gold and use the gold files to score the submissions. The
dates of the second phase will be announced.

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
  `\ps verb transitive`). As in the SIL MDF manual, data fields (`\ps`, `\ge`,
  `\gn`, `\hm`, `\sn`, `\cf`, …) leave off the punctuation that ends them, which
  MDF adds when it prints the dictionary (`v. tr.` → `\ps v. tr`), and free-form
  fields (examples `\xv` `\xe` `\xn` `\xr`, notes `\nt` `\np`, …) keep it. The
  evaluator ignores punctuation at the end of a value (`.` `,` `;` `:` and
  their full-width forms), so both forms score the same;
* homonym numbers (`\hm`) are Arabic digits, also where the dictionary prints
  Roman numerals (`DI-ÖK'-HÖ, III.` → `\hm 3`);
* running heads and page numbers are not part of the MDF.

`st2027-check-mdf` (installed with the evaluator, see section 5) checks MDF
files against these rules: entities, `\hm` digits, blocks other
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

ST2027 uses the tasks, the data and the metrics of the MUDIDI paper as a
start. We changed the evaluator. Now a different layout does not decrease the
score when the content is correct. We also made the data and the format rules
consistent. Thus, you cannot compare ST2027 scores
with the scores in the paper. The table gives the main changes.
[METRICS.md](METRICS.md#differences-from-the-mudidi-paper) gives all the
changes and their measured effect.

| Item | MUDIDI paper | ST2027 | Reason |
|---|---|---|---|
| Reading order | The metric is `ReadOrderEdit`. It is the normalized edit distance of OmniDocBench between the gold line sequence and the predicted line sequence. | The metric is `ReadOrderError`. It is 1 − edge accuracy: the part of the lines that do not have their gold successor after them. The evaluator uses only the lines that it finds in the gold. | In the paper, a page with swapped columns got 0.98. A random page got 0.99. A page with the correct order and different line breaks got 0.31. A page with only half of the text got 0.41. Now these pages get 0.02, 0 and 0. Random pages and reversed pages get 1. |
| Stage 1 text alignment | The evaluator aligns the text line by line. | The evaluator makes three alignments: line by line, the full page, and the full page in gold order. It uses the alignment with the fewest edits. | In the paper, a page with different line breaks got a GCER of 0.41 to 0.75. Now it gets 0. |
| Joined, split and extra lines | When a line break was at a different word, the evaluator counted the words two times. The evaluator ignored the predicted lines that it did not pair. | The evaluator merges adjacent lines with different line breaks. It counts all the predicted lines that it does not pair. | Line breaks do not change the score. Additional junk text decreases the score. |
| Markup F1 | The evaluator read the tags line by line. | The evaluator reads the tags on the full page. When the gold and the prediction have no bold text and no italic text, F1 is 1. | A tag across a line break does not decrease the score. A page without bold text or italic text gets 1, not 0. |
| MDF entries | An empty line starts a new entry. | An empty line or a `\lx` line starts a new entry. The evaluator ignores a byte-order mark at the start of the file. | In the paper, valid MDF without empty lines between the entries got 0. |
| MDF field matching | Upper case letters and lower case letters were different. Punctuation at the end of a value was part of the value. The evaluator paired the entries by the written field order. `\ge` = `\de` and `\gn` = `\dn`. | Upper case letters and lower case letters are the same. The evaluator ignores punctuation at the end of a value. It pairs the entries by the written order and by the sorted order, and uses the better result. `\gr` = `\dr` also. | In the paper, `APO` and `apo` were different values, and `v. tr` and `v. tr.` were different values. Sometimes the evaluator did not pair an entry because the field order was different. A parsing guide tells some systems to use `\dr`, and these systems lost points. |
| Field order | The evaluator did not measure the field order. | `FieldOrderError` measures the field order. The evaluator shows it as a separate value. | A different field order does not decrease Entry F1 or MDF Fields F1. |
| Gold data | MUDIDI v1.0.0. | MUDIDI [v1.1.0](https://huggingface.co/datasets/Davidsamuel101/MUDIDI#changelog). We corrected incorrect tags, text that the scan added, final periods in MDF values, and some Syriac lines. We added the dictionary introductions. | The gold agrees with the format rules in section 3. |
| Format rules | The paper gives the rules. | Section 3 gives the rules with real examples: tables, mixed scripts, text that the scan added, and MDF values. `st2027-check-mdf` examines the MDF files. | Before, the scores for unclear cases were not consistent. |
| Test data | The test pages are MUDIDI pages. | The test pages come from new dictionaries. We release them in two phases. Use MUDIDI to develop and train your system. | The evaluation uses dictionaries that the systems did not see before. |

## 7 Baselines

We provide reference baselines for both subtasks:

* **Subtask 1 (OCR):** [baseline/README.md](baseline/README.md) contains
  predictions, per-dictionary breakdowns, and `st2027-eval stage1` outputs on
  MUDIDI v1.1.0 (30 dictionaries, 90 pages) for two open-source OCR systems:
  **Tesseract 5.5.1** (`tessdata_best`) and **PaddleOCR-VL-1.8**
  (`paddleocr 3.8.0`).

  | System | Pages | GCER ↓ | WER ↓ | TextEdit ↓ | Markup F1 ↑ | ReadOrderError ↓ |
  |---|---:|---:|---:|---:|---:|---:|
  | Tesseract 5.5.1 (`tessdata_best`) | 90/90 | 0.1593 | 0.3851 | 0.1803 | 0.0000 | 0.0988 |
  | PaddleOCR-VL-1.8 (`paddleocr 3.8.0`) | 90/90 | 0.1588 | 0.2802 | 0.1570 | 0.0002 | 0.0479 |

* **Subtask 2 (dictionary parsing):**
  [src/st2027/stage2/baseline/txt2mdf/](src/st2027/stage2/baseline/txt2mdf/README.md)
  provides `txt2mdf`, a supervised span-classification baseline using a
  pre-trained BERT encoder with cross-attention between the dictionary text and
  JSON parsing rules (`python3 -m mdf_tagger`). See its
  [README](src/st2027/stage2/baseline/txt2mdf/README.md) for training and
  prediction commands.

## 8 Participation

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
