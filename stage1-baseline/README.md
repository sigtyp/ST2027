# SIGTYP 2027 Stage 1 OCR Baselines (MUDIDI)

Official Stage 1 OCR baseline predictions and `st2027-eval stage1` evaluation results on the **MUDIDI** dataset (`Davidsamuel101/MUDIDI`: 30 dictionaries, 90 gold-annotated pages).

## Overall Results (90/90 pages, 30 dictionaries)

| System | Pages | GCER ↓ | WER ↓ | TextEdit ↓ | Markup F1 ↑ | Bold F1 ↑ | Italic F1 ↑ | ReadOrderError ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Tesseract 5.5.1** (`tessdata_best`) | 90/90 | 0.1593 | 0.3851 | 0.1803 | 0.0000 | 0.0000 | 0.0000 | 0.0988 |
| **PaddleOCR-VL-1.8** (`paddleocr 3.8.0`) | 90/90 | 0.1588 | 0.2802 | 0.1570 | 0.0002 | 0.0004 | 0.0000 | 0.0479 |

- **PaddleOCR-VL-1.8** achieves lower GCER on **20/30** dictionaries, lower WER on **26/30** dictionaries (cutting overall WER from `0.3851` to `0.2802`), and cuts overall `ReadOrderError` roughly in half (`0.0988` → `0.0479`).
- Overall GCER is nearly tied (`0.1588` vs. `0.1593`) because PaddleOCR-VL-1.8 suffers severe regressions on several non-Latin/historical scripts and multi-column layouts misclassified as tables (`Yiddish-English`, `Khmer-English`, `Na-English-Chinese-French`, `Thai-Russian`, `Kashmiri-English`, `Georgian-Russian`, `Assyrian-English`). In particular, `Khmer-English/page_116` was classified as a single table block and entered a degenerate repetition loop (stripped during flat export).
- Both baselines score near zero on `Markup_F1` (`0.0000` for Tesseract, `0.0002` for PaddleOCR-VL-1.8; `Canala-English` is vacuously `1.0000` because gold has zero bold/italic spans), highlighting typographic markup preservation (`<b>`/`<i>`) as a central challenge of Stage 1.

## Directory Structure

```text
ST2027/baseline/
├── README.md                          # This summary
├── tesseract/                         # ST2027 submission layout (<Dict>/stage1/<page>.txt)
├── tesseract_manifest.json            # Per-page runtime, flags, and -l language mapping
├── paddleocr_vl_1_8/                  # ST2027 submission layout (<Dict>/stage1/<page>.txt)
├── paddleocr_vl_1_8_manifest.json     # Spartan GPU inference metadata
└── eval/
    ├── tesseract/                     # stage1_pages.csv, stage1_dictionaries.csv, stage1_report.json
    └── paddleocr_vl_1_8/              # stage1_pages.csv, stage1_dictionaries.csv, stage1_report.json
```

## Systems & Reproducibility

### 1. Tesseract 5.5.1 (`tessdata_best`)

- **Version:** `tesseract 5.5.1` with `tesseract-ocr/tessdata_best` LSTM models (24 language packs)
- **Settings:** `300` DPI rasterization via PyMuPDF, `--oem 1`, `--psm 3` (automatic page segmentation), per-dictionary `-l` language packs
- **Runtime:** 152.0s total on local CPU (90 pages)
- **Command:**
  ```bash
  TESSDATA_PREFIX="$(pwd)/tmp/tessdata_best" uv run python scripts/run_sigtyp_stage1_tesseract.py \
      --dataset-root dataset/MUDIDI \
      --output-dir ST2027/baseline/tesseract \
      --manifest ST2027/baseline/tesseract_manifest.json
  ```

### 2. PaddleOCR-VL-1.8 (`paddleocr 3.8.0`)

- **Model:** `PaddlePaddle/PaddleOCR-VL-1.8` (`PP-DocLayoutV4` + `PaddleOCR-VL-1.8-0.9B`), `paddleocr==3.8.0`, `paddlepaddle-gpu==3.2.0` (cu126)
- **Settings:** `PaddleOCRVL(pipeline_version="v1.8")`, `200` DPI rasterization via PyMuPDF, `use_queues=False`, `max_new_tokens=2048`
- **Hardware:** University of Melbourne Spartan HPC (`gpu-a100-mig`, `1g.10gb` A100 slice, `FLAGS_use_stream_safe_cuda_allocator=0`, `FLAGS_allocator_strategy=auto_growth`)
- **Export:** Converted raw Markdown/JSON outputs to ST2027 flat text via `mudidi.ocr.adapters.flat_export.page_dir_to_flat_parts`
- **Commands:**
  ```bash
  # GPU inference on Spartan
  sbatch scripts/spartan_paddleocr_vl_1_8.slurm

  # Export raw artifacts to ST2027 submission layout
  uv run python scripts/run_sigtyp_stage1_paddleocr_vl.py export \
      --raw-output-dir tmp/sigtyp_paddle_vl18_raw \
      --output-dir ST2027/baseline/paddleocr_vl_1_8
  ```

### Official Evaluation Commands

```bash
cd ST2027
.venv/bin/st2027-eval stage1 --gold ../dataset/MUDIDI --pred baseline/tesseract --output-dir baseline/eval/tesseract
.venv/bin/st2027-eval stage1 --gold ../dataset/MUDIDI --pred baseline/paddleocr_vl_1_8 --output-dir baseline/eval/paddleocr_vl_1_8
```

## Per-Dictionary Results

| Dictionary | Tesseract `-l` | Tess GCER | Paddle GCER | Tess WER | Paddle WER | Tess TextEdit | Paddle TextEdit | Tess ReadOrd | Paddle ReadOrd |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Assyrian-English | `eng+heb+grc` | 0.2746 | 0.3959 | 0.5570 | 0.4914 | 0.3133 | 0.6686 | 0.0490 | 0.0000 |
| Bengalese-English | `ben+eng` | 0.1690 | 0.1003 | 0.3920 | 0.1660 | 0.1999 | 0.0952 | 0.0680 | 0.0000 |
| Canala-English | `eng` | 0.0742 | 0.0366 | 0.2128 | 0.1370 | 0.1003 | 0.0509 | 0.0247 | 0.0000 |
| Chepang-English | `eng` | 0.0663 | 0.0485 | 0.2305 | 0.1863 | 0.0627 | 0.0684 | 0.0000 | 0.0000 |
| Chukchi-Russian | `rus` | 0.1195 | 0.1135 | 0.7063 | 0.6640 | 0.1169 | 0.1114 | 0.0000 | 0.0000 |
| Circassian-English-Turkish | `eng+ara+tur` | 0.5304 | 0.2675 | 0.8266 | 0.6060 | 0.5294 | 0.2643 | 0.0476 | 0.0000 |
| Efik-English | `eng` | 0.0845 | 0.0378 | 0.2401 | 0.1126 | 0.0837 | 0.0704 | 0.0478 | 0.0000 |
| Evenki-Russian | `rus` | 0.0901 | 0.1341 | 0.4413 | 0.4752 | 0.0986 | 0.1304 | 0.0512 | 0.0219 |
| Georgian-Russian | `kat+rus` | 0.1844 | 0.4128 | 0.5965 | 0.7513 | 0.1810 | 0.4128 | 0.0951 | 0.0454 |
| Gojri-English-Hindi | `urd+hin+eng` | 0.1917 | 0.0180 | 0.5435 | 0.0528 | 0.1900 | 0.0373 | 0.0000 | 0.0000 |
| Greek-English | `grc+ell+eng` | 0.0665 | 0.0458 | 0.2633 | 0.2075 | 0.0857 | 0.0370 | 0.0122 | 0.0000 |
| Gujarati-English | `guj+eng` | 0.1155 | 0.1302 | 0.3489 | 0.2985 | 0.1161 | 0.1821 | 0.0476 | 0.0000 |
| Iñupiatun Eskimo-English | `eng` | 0.0256 | 0.0260 | 0.1280 | 0.0793 | 0.0263 | 0.0613 | 0.0275 | 0.0000 |
| Japanese-English | `jpn+eng` | 0.1099 | 0.0337 | 0.3592 | 0.1359 | 0.1066 | 0.0520 | 0.0750 | 0.0000 |
| Kashmiri-English | `urd+ara+eng` | 0.3323 | 0.4298 | 0.6836 | 0.5717 | 0.3289 | 0.4303 | 0.9896 | 0.6250 |
| Khmer-English | `khm+eng` | 0.2882 | 0.4714 | 0.5163 | 0.4938 | 0.4138 | 0.9822 | 0.1256 | 0.3333 |
| Malay-English | `msa+ara+eng` | 0.3462 | 0.0909 | 0.6976 | 0.2705 | 0.3111 | 0.0749 | 0.0913 | 0.0000 |
| Na-English-Chinese-French | `eng+chi_sim+fra` | 0.1813 | 0.4695 | 0.4565 | 0.3237 | 0.2407 | 0.2905 | 0.0831 | 0.0000 |
| Nahuatl-French | `fra` | 0.1057 | 0.0249 | 0.3462 | 0.1098 | 0.1054 | 0.0249 | 0.2467 | 0.0000 |
| Punjabi-English | `pan+eng` | 0.1741 | 0.1428 | 0.3837 | 0.3191 | 0.2006 | 0.1426 | 0.1121 | 0.0190 |
| Reel-English | `eng` | 0.2618 | 0.1337 | 0.4550 | 0.3352 | 0.2773 | 0.1562 | 0.0682 | 0.0000 |
| Ritharngu-English | `eng` | 0.0553 | 0.0263 | 0.2358 | 0.1281 | 0.0550 | 0.0395 | 0.3280 | 0.0000 |
| Sanskrit-English | `san+eng` | 0.1293 | 0.0973 | 0.2778 | 0.2498 | 0.1310 | 0.1270 | 0.0448 | 0.0000 |
| Shilluk-English | `eng` | 0.0672 | 0.0086 | 0.1317 | 0.0396 | 0.0850 | 0.0191 | 0.0000 | 0.0000 |
| Syriac-English | `syr+eng` | 0.4137 | 0.2442 | 0.5761 | 0.3247 | 0.4015 | 0.2166 | 0.1016 | 0.0000 |
| Telugu-English | `tel+eng` | 0.1127 | 0.0957 | 0.2725 | 0.2304 | 0.1403 | 0.1348 | 0.0978 | 0.0000 |
| Thai-Russian | `tha+rus` | 0.1602 | 0.4620 | 0.5057 | 0.7350 | 0.1652 | 0.2724 | 0.0106 | 0.0000 |
| Tiri-English | `eng` | 0.0673 | 0.0457 | 0.1810 | 0.1640 | 0.0852 | 0.0578 | 0.0119 | 0.0119 |
| Vernacular Syriac-Kurdish_Turkish-English | `syr+ara+eng` | 0.4255 | 0.3200 | 0.6416 | 0.4394 | 0.3947 | 0.3097 | 0.0459 | 0.0115 |
| Yiddish-English | `yid+eng` | 0.1864 | 0.5130 | 0.4526 | 0.5531 | 0.1755 | 0.6460 | 0.0620 | 0.3704 |
| **Overall (90 pages)** | — | **0.1593** | **0.1588** | **0.3851** | **0.2802** | **0.1803** | **0.1570** | **0.0988** | **0.0479** |
