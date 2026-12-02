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
| Subtask 1: transcription (OCR) | page PDF (+ introductory pages, alphabet) | one flat text file per page | GCER, WER, Markup F1, ReadOrderError |
| Subtask 2: dictionary parsing | gold Stage 1 transcription of the page | one MDF file per page | Entry F1, MDF Fields F1, ReadOrderError |
| Combined task | page PDF (+ introductory pages, alphabet) | one MDF file per page | Entry F1, MDF Fields F1, ReadOrderError |

Systems are evaluated per dictionary, on a three-page sample of each. Data
contributors then vote for the system they want to use to digitize their full
dictionary. Systems are also compared on estimated cost and token usage
(for API and subscription models), reproducibility, and ease of use.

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
| `Dictionary pages/page_X.pdf` | three scanned pages | **input** |
| `Alphabet list/alphabet.txt` | the source-language alphabet | optional input |
| `dictionary_languages.yaml` | source and target languages, writing systems | optional input |
| `Stage 1 Gold OCR/page_X/page_X_stage1_GOLD_flat.txt` | gold transcription | **Subtask 1 reference**, Subtask 2 input |
| `Stage 1 Gold OCR/page_X/page_X_stage1_GOLD.tsv` | the same transcription with explicit columns | not evaluated |
| `Stage 1 Gold OCR/page_X/page_X_lang.json` | language/script spans of the gold text | not evaluated |
| `Stage 2 Gold Cheat Sheet/mdf_parsing_guide.json` | the dictionary's MDF markers, parsing rules, and abbreviations, derived from its introduction | optional input |
| `Stage 2 MDF file/page_X/page_X.mdf.txt` | gold MDF | **Subtask 2 / Combined reference** |
| `Stage 2 MDF file/page_X/page_X_mdf_lang_projection.json` | auxiliary | not evaluated |

The current release has 30 dictionaries with three Stage 1 gold pages each and
gold MDF for one page in ten of them. More Stage 2 pages are being added. The
test data will have the same layout, with MDF gold for all three pages.

## 3 Output format

### Stage 1: flat transcription

One UTF-8 plain-text file per page. **One printed line per text line.**
Lines are aligned to gold lines, so keep the printed line breaks; joining or
splitting lines costs little, but the closer the lines are to the print, the
more reliable the alignment.

* **Reading order.** Header lines (running heads, page numbers) first, then the
  body, then footer lines. In a multi-column layout, the body is column-major:
  the whole first column top to bottom, then the next column. When the columns
  form rows of one entry (for example a headword on the left and its gloss on
  the right), order the lines row by row instead, left to right within a row,
  as a reader would follow one entry.
* **Text.** Transcribe exactly what is printed: keep diacritics, punctuation,
  original spelling, and line-end hyphens (`son-` followed by `orous` on the next
  line). Do not correct, expand, or translate. No blank lines.
* **Markup.** Mark bold with `<b>…</b>` and italic with `<i>…</i>`; tags may
  nest. Other typographic features (small caps, colour, superscripts) may use
  further tags such as `<sup>`, `<sub>`, `<t1>`, `<t2>`. Document what each
  custom tag encodes in your system description. Only `<b>` and `<i>` are
  scored; every tag is removed before the text metrics are computed.

Example (`Efik-English`, page 13):

```text
DIM 4 DUT
Art; Äll.—Met; Thëre.—Ravine; Bid.—Ñ=ng.
<b>DÏM'-E</b>, <i>v.</i>, <b>DUM'-E</b>, <i>v. tr.</i> To make
sonorous, big, as the voice.
Odïme uyu ke itöñ, <i>He makes his</i>
<i>voice big in his throat.</i>
```

### Stage 2: MDF

One UTF-8 plain-text file per page in Toolbox standard format:

* one field per line, `\marker value`;
* one entry per block, entries separated by a blank line; an entry normally
  starts with `\lx`;
* a line without a leading `\marker` continues the field above it.

Use the standard MDF markers (`\lx` headword, `\ps` part of speech, `\ge`
English gloss, `\gn` national-language gloss, `\de` definition, `\sn` sense
number, `\xv`/`\xe` example and translation, `\cf` cross-reference, …). The
dictionary's `mdf_parsing_guide.json` lists the markers its gold uses and how
to recognize them. Formatting tags are not needed in MDF values; `<b>` and `<i>`
are ignored when scoring.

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

## 4 Submission layout

Name each dictionary folder exactly as in the dataset and each file after its
input PDF (`page_13.pdf` → `page_13`):

```text
<team>_<system>/
├── Efik-English/
│   ├── stage1/
│   │   ├── page_13.txt
│   │   ├── page_25.txt
│   │   └── page_32.txt
│   ├── stage2/            # Subtask 2: parsed from the gold Stage 1 text
│   │   └── page_13.mdf.txt
│   └── combined/          # Combined task: produced from the PDF
│       └── page_13.mdf.txt
└── Chukchi-Russian/
    └── …
```

Include only the tracks you participate in. Within a track, a page that has
gold but no file is scored as an empty prediction (the worst score), and files
that match no gold page are reported and ignored. Run `st2027-eval` on your
submission folder before sending it to check names and coverage.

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

The evaluator builds on the MUDIDI paper's scoring and is more tolerant of
layout differences that do not change the content: joined, split or re-wrapped
lines, columns or entries in a different order, formatting tags that span line
breaks, fields in a different order within an entry, letter case in MDF values,
and MDF entries without blank lines between them. Reading order is
scored as the share of places where the reading jumps (`ReadOrderError`), and
Stage 2 adds a separate `FieldOrderError` for field order within entries. Scores
therefore differ somewhat from the paper's tables; the changes are listed in
[METRICS.md](METRICS.md#differences-from-the-mudidi-paper).
[METRICS.md](METRICS.md) defines each metric, its normalization, and how
pages are pooled into dictionary and overall scores.

## 6 Participation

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
