"""Gold and submission directory layouts.

Gold (MUDIDI dataset, ``dictionaries/`` folder)::

    <Dictionary>/Stage 1 Gold OCR/<page>/<page>_stage1_GOLD_flat.txt
    <Dictionary>/Stage 2 MDF file/<page>/<page>.mdf.txt

Submission::

    <Dictionary>/stage1/<page>.txt        Subtask 1 (OCR)
    <Dictionary>/stage2/<page>.mdf.txt    Subtask 2 (parsing from the gold transcription)
    <Dictionary>/combined/<page>.mdf.txt  Combined task (PDF to MDF)
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Literal, Sequence

Track = Literal["stage1", "stage2", "combined"]

TRACKS: tuple[Track, ...] = ("stage1", "stage2", "combined")

_GOLD_DIR: Dict[Track, str] = {
    "stage1": "Stage 1 Gold OCR",
    "stage2": "Stage 2 MDF file",
    "combined": "Stage 2 MDF file",
}
_GOLD_SUFFIX: Dict[Track, str] = {
    "stage1": "_stage1_GOLD_flat.txt",
    "stage2": ".mdf.txt",
    "combined": ".mdf.txt",
}
PRED_SUFFIX: Dict[Track, str] = {
    "stage1": ".txt",
    "stage2": ".mdf.txt",
    "combined": ".mdf.txt",
}


@dataclass(frozen=True)
class PageTask:
    """One gold page and the submission file expected for it."""

    dictionary: str
    page: str
    gold_path: Path
    pred_path: Path

    @property
    def submitted(self) -> bool:
        return self.pred_path.is_file()


def _nfc(name: str) -> str:
    # macOS may store folder names decomposed (e.g. "Iñupiatun"); compare in NFC.
    return unicodedata.normalize("NFC", name)


def resolve_gold_root(path: Path) -> Path:
    """Accept either the dataset root or its ``dictionaries/`` folder."""
    nested = path / "dictionaries"
    return nested if nested.is_dir() else path


def _subdirs_by_nfc(root: Path) -> Dict[str, Path]:
    if not root.is_dir():
        return {}
    return {_nfc(p.name): p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")}


def discover_tasks(
    gold_root: Path,
    pred_root: Path,
    track: Track,
    dictionaries: Sequence[str] | None = None,
) -> List[PageTask]:
    """List every gold page for ``track`` with its expected submission path."""
    gold_dicts = _subdirs_by_nfc(resolve_gold_root(gold_root))
    pred_dicts = _subdirs_by_nfc(pred_root)
    wanted = {_nfc(d) for d in dictionaries} if dictionaries else None
    if wanted:
        unknown = wanted - gold_dicts.keys()
        if unknown:
            raise SystemExit(f"Unknown dictionaries (not in gold): {sorted(unknown)}")

    tasks: List[PageTask] = []
    for name in sorted(gold_dicts):
        if wanted is not None and name not in wanted:
            continue
        gold_stage_dir = gold_dicts[name] / _GOLD_DIR[track]
        if not gold_stage_dir.is_dir():
            continue
        pred_dir = pred_dicts.get(name, pred_root / name) / track
        for page_dir in sorted(p for p in gold_stage_dir.iterdir() if p.is_dir()):
            gold_path = page_dir / f"{page_dir.name}{_GOLD_SUFFIX[track]}"
            if not gold_path.is_file():
                continue
            tasks.append(
                PageTask(
                    dictionary=name,
                    page=page_dir.name,
                    gold_path=gold_path,
                    pred_path=pred_dir / f"{page_dir.name}{PRED_SUFFIX[track]}",
                )
            )
    return tasks


def unexpected_files(
    gold_root: Path,
    pred_root: Path,
    track: Track,
    tasks: Sequence[PageTask],
    dictionaries: Sequence[str] | None = None,
) -> List[Path]:
    """Submission files for ``track`` that match no gold page (ignored when scoring).

    Catches misspelled dictionary folders and page names. Dictionaries excluded
    by ``dictionaries`` are not checked.
    """
    gold_names = _subdirs_by_nfc(resolve_gold_root(gold_root)).keys()
    wanted = {_nfc(d) for d in dictionaries} if dictionaries else None
    expected = {t.pred_path.resolve() for t in tasks}
    unexpected: List[Path] = []
    for name, pred_dir in sorted(_subdirs_by_nfc(pred_root).items()):
        if name in gold_names and wanted is not None and name not in wanted:
            continue
        for path in sorted((pred_dir / track).glob("*")):
            if path.is_file() and path.resolve() not in expected:
                unexpected.append(path)
    return unexpected
