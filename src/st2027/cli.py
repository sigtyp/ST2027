"""``st2027-eval``: score SIGTYP 2027 dictionary digitization submissions.

Examples::

    st2027-eval stage1 -g MUDIDI/dictionaries -p my_submission -o results/
    st2027-eval stage2 -g MUDIDI/dictionaries -p my_submission
    st2027-eval stage1 -g gold_page.txt -p predicted_page.txt
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Sequence

from st2027 import layout
from st2027.layout import PageTask, Track
from st2027.stage1 import evaluate as stage1
from st2027.stage2 import evaluate as stage2

OVERALL = "__overall__"


@dataclass(frozen=True)
class _Scorer:
    evaluate_page: Callable[[Path | None, Path], object]
    page_scores: Callable[[object], dict]
    aggregate_scores: Callable[[Sequence[object]], dict]
    page_details: Callable[[object], dict]


_STAGE1 = _Scorer(
    stage1.evaluate_flat_page,
    stage1.page_scores,
    stage1.aggregate_scores,
    stage1.page_details,
)
_STAGE2 = _Scorer(
    stage2.evaluate_mdf_page,
    stage2.page_scores,
    stage2.aggregate_scores,
    stage2.page_details,
)
SCORERS: Dict[Track, _Scorer] = {"stage1": _STAGE1, "stage2": _STAGE2, "combined": _STAGE2}

# Metrics shown in the terminal summary (all metrics go to the CSV/JSON files).
HEADLINE: Dict[Track, tuple[str, ...]] = {
    "stage1": ("GCER", "WER", "TextEdit", "Markup_F1", "ReadOrderError"),
    "stage2": ("Entry_F1", "MDF_Fields_F1", "ReadOrderError", "FieldOrderError"),
    "combined": ("Entry_F1", "MDF_Fields_F1", "ReadOrderError", "FieldOrderError"),
}


def _rounded(scores: dict, digits: int = 6) -> dict:
    return {k: round(v, digits) for k, v in scores.items()}


def _print_table(rows: List[dict], columns: Sequence[str]) -> None:
    headers = ["dictionary", "pages", *columns]
    cells = [
        [row["dictionary"], f"{row['submitted_pages']}/{row['pages']}"]
        + [f"{row[c]:.4f}" for c in columns]
        for row in rows
    ]
    widths = [max(len(h), *(len(r[i]) for r in cells)) for i, h in enumerate(headers)]
    print("  ".join(h.ljust(w) for h, w in zip(headers, widths)))
    for r in cells:
        print("  ".join(c.ljust(w) for c, w in zip(r, widths)))


def _write_csv(path: Path, rows: List[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _evaluate_single(track: Track, gold: Path, pred: Path) -> int:
    if not pred.is_file():
        print(f"error: --gold is a file, so --pred must be a file: {pred}", file=sys.stderr)
        return 2
    scorer = SCORERS[track]
    metrics = scorer.evaluate_page(pred, gold)
    print(
        json.dumps(
            {
                "scores": _rounded(scorer.page_scores(metrics)),
                "details": scorer.page_details(metrics),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def _evaluate_submission(
    track: Track,
    gold: Path,
    pred: Path,
    output_dir: Path | None,
    dictionaries: Sequence[str] | None,
) -> int:
    if not pred.is_dir():
        print(f"error: submission directory not found: {pred}", file=sys.stderr)
        return 2
    tasks = layout.discover_tasks(gold, pred, track, dictionaries)
    if not tasks:
        print(f"error: no {track} gold pages found under {gold}", file=sys.stderr)
        return 2
    scorer = SCORERS[track]

    missing = [t for t in tasks if not t.submitted]
    for path in layout.unexpected_files(gold, pred, track, tasks, dictionaries):
        print(f"warning: ignoring file that matches no gold page: {path}", file=sys.stderr)
    if missing:
        print(
            f"warning: {len(missing)}/{len(tasks)} pages missing from the submission; "
            "they are scored as empty predictions:",
            file=sys.stderr,
        )
        for t in missing:
            print(f"  {t.pred_path}", file=sys.stderr)

    by_dict: Dict[str, List[tuple[PageTask, object]]] = {}
    for task in tasks:
        metrics = scorer.evaluate_page(task.pred_path if task.submitted else None, task.gold_path)
        by_dict.setdefault(task.dictionary, []).append((task, metrics))

    page_rows: List[dict] = []
    dict_rows: List[dict] = []
    report: dict = {"track": track, "gold": str(gold), "submission": str(pred), "dictionaries": {}}
    for name, results in by_dict.items():
        dict_scores = scorer.aggregate_scores([m for _, m in results])
        dict_rows.append(
            {
                "dictionary": name,
                "pages": len(results),
                "submitted_pages": sum(t.submitted for t, _ in results),
                **_rounded(dict_scores),
            }
        )
        pages_report = {}
        for task, metrics in results:
            scores = _rounded(scorer.page_scores(metrics))
            page_rows.append(
                {
                    "dictionary": name,
                    "page": task.page,
                    "submitted": task.submitted,
                    **scores,
                }
            )
            pages_report[task.page] = {
                "submitted": task.submitted,
                "scores": scores,
                "details": scorer.page_details(metrics),
            }
        report["dictionaries"][name] = {
            "scores": _rounded(dict_scores),
            "pages": pages_report,
        }

    all_metrics = [m for results in by_dict.values() for _, m in results]
    overall = _rounded(scorer.aggregate_scores(all_metrics))
    dict_rows.append(
        {
            "dictionary": OVERALL,
            "pages": len(tasks),
            "submitted_pages": len(tasks) - len(missing),
            **overall,
        }
    )
    report["overall"] = {
        "pages": len(tasks),
        "submitted_pages": len(tasks) - len(missing),
        "scores": overall,
    }

    _print_table(dict_rows, HEADLINE[track])
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        _write_csv(output_dir / f"{track}_pages.csv", page_rows)
        _write_csv(output_dir / f"{track}_dictionaries.csv", dict_rows)
        (output_dir / f"{track}_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"\nWrote {track}_pages.csv, {track}_dictionaries.csv, {track}_report.json to {output_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="st2027-eval",
        description="Evaluate SIGTYP 2027 dictionary digitization submissions.",
    )
    sub = parser.add_subparsers(dest="track", required=True)
    help_text = {
        "stage1": "Subtask 1: flat OCR transcription vs Stage 1 gold.",
        "stage2": "Subtask 2: MDF parsed from the gold transcription vs Stage 2 gold.",
        "combined": "Combined task: MDF produced from the page PDFs vs Stage 2 gold.",
    }
    for track in layout.TRACKS:
        p = sub.add_parser(track, help=help_text[track], description=help_text[track])
        p.add_argument(
            "-g",
            "--gold",
            required=True,
            type=Path,
            help="Dataset root, its dictionaries/ folder, or a single gold file.",
        )
        p.add_argument(
            "-p",
            "--pred",
            required=True,
            type=Path,
            help="Submission root directory, or a single prediction file.",
        )
        p.add_argument(
            "-o",
            "--output-dir",
            type=Path,
            default=None,
            help="Write per-page CSV, per-dictionary CSV, and a JSON report here.",
        )
        p.add_argument(
            "--dictionaries",
            nargs="+",
            default=None,
            metavar="NAME",
            help="Only evaluate these dictionary folders (default: every gold dictionary).",
        )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    track: Track = args.track
    if args.gold.is_file():
        return _evaluate_single(track, args.gold, args.pred)
    if not args.gold.is_dir():
        print(f"error: gold path not found: {args.gold}", file=sys.stderr)
        return 2
    return _evaluate_submission(track, args.gold, args.pred, args.output_dir, args.dictionaries)


if __name__ == "__main__":
    raise SystemExit(main())
