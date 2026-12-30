"""Data handling for the MDF span tagger.

* reads dictionary text (plain text or markup) from a list of files,
* reads rules from a JSON file,
* splits long dictionaries into overlapping ModernBERT windows,
* selects relevant rules per window via ``seek_mdf.rule_relevance``,
* obtains gold token labels via ``seek_mdf.span_class_vec``.

External contracts (proposed)
-----------------------------
seek_mdf.rule_relevance(rule, rule_text, window_text, *, source, char_span) -> float
    rule         the raw JSON object of the rule (dict / str), as in the rules file
    rule_text    the textual rendering of the rule fed to ModernBERT
    window_text  the dictionary text covered by the current window
    source       path of the dictionary file the window comes from
    char_span    (start, end) character offsets of the window inside that file
    returns      relevance degree in [0.0, 1.0]

seek_mdf.span_class_vec(encoded, text, *, source, reference, num_classes) -> list[tuple]
    encoded      tokenizer output for one window: dict with "input_ids",
                 "offset_mapping" (absolute char offsets into ``text``),
                 "special_tokens_mask" and "tokens"
    text         the full text of the dictionary file
    source       path of the dictionary file
    reference    gold annotation for the file (path or None), passed through
                 unchanged from the --gold command-line argument
    num_classes  encode_mdf.num_classes()
    returns      one probability vector (tuple of length num_classes) per token
"""
from __future__ import annotations

import random
import copy
import json

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Sequence

import torch

import mdf_process.seek_mdf as seek_mdf
import mdf_process.encode_mdf as encode_mdf

#An experimental feature -- adds rules to facilitate recognition of field tags
#(Set to True to activate)
LEARN_MOCK_RULES = False

# --------------------------------------------------------------------------- #
# Rules
# --------------------------------------------------------------------------- #
@dataclass
class Rule:
    index: int
    raw: Any
    text: str
    file_idx: int
    ANY_FILE_IDX=-1
    MOCK_FILE_IDX=-2


_RULE_FIELDS = ("marker", "name", "field", "description", "pattern",
                "position", "example", "examples")


def rule_to_text(item: Any) -> str:
    """Render one JSON rule as text for the rule encoder."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        if "text" in item:
            return str(item["text"])
        parts = []
        for key in _RULE_FIELDS:
            if key in item:
                value = item[key]
                if isinstance(value, (list, tuple)):
                    value = "; ".join(map(str, value))
                parts.append(f"{key}: {value}")
        if parts:
            return " | ".join(parts)
    return json.dumps(item, ensure_ascii=False)

def mdf_mock_rule(mdf_field_idx):
    return "Recognise all as " + encode_mdf.field_spec_splited[mdf_field_idx][0]

def mock_rules(next_rule_idx):
    return [Rule(i, item,
                 rule_to_text(item), Rule.MOCK_FILE_IDX) for i, item in enumerate([mdf_mock_rule(f_i) for f_i in range(1,len(encode_mdf.field_spec_splited))], start=next_rule_idx)]

def load_rules(path: str | Path, per_dictionary_paths: Sequence[str]) -> list[Rule]:
    rules = []
    if path:
        rules = load_rules_one_file(Rule.ANY_FILE_IDX, path, 0)
    if per_dictionary_paths:
      for f_i, p in enumerate(per_dictionary_paths):
        rules += load_rules_one_file(f_i, p, len(rules))
    if LEARN_MOCK_RULES:
        rules += mock_rules(len(rules))
    return rules

def load_rules_one_file(file_idx: int, path: str, next_rule_idx) -> list[Rule]:
    """Accepts a list of rules, {"rules": [...]}, or a {marker: description} map."""
    with open(path, encoding="utf-8") as f:
        print(path) #debug
        data = json.load(f)
    if isinstance(data, dict):
        items = data.get("rules", data)
        if isinstance(items, dict):
            items = [{"marker": k, "description": v} for k, v in items.items()]
    else:
        items = data
    return [Rule(i, item, rule_to_text(item), file_idx) for i, item in enumerate(items, start=next_rule_idx)]


def tokenize_rules(rules: Sequence[Rule], tokenizer, max_rule_tokens: int):
    """Tokenise every rule once; returns input_ids / attention_mask tensors [R, L]."""
    enc = tokenizer([r.text for r in rules], max_length=max_rule_tokens,
                    truncation=True, padding="max_length", return_tensors="pt")
    return enc["input_ids"], enc["attention_mask"]


# --------------------------------------------------------------------------- #
# Dictionary text
# --------------------------------------------------------------------------- #
def read_texts(paths: Sequence[str | Path]) -> list[tuple[str, str]]:
    out = []
    for p in paths:
        with open(p, encoding="utf-8", errors="replace") as f:
            out.append((str(p), f.read()))
    return out


@dataclass
class Window:
    source: str
    window_id: int
    char_span: tuple[int, int]
    input_ids: list[int]
    offsets: list[tuple[int, int]]
    special: list[bool]
    rule_ids: list[int] = field(default_factory=list)
    rule_weights: list[float] = field(default_factory=list)
    labels: Optional[list[tuple]] = None


def select_rules(rules: Sequence[Rule],
                 window_text: str,
                 source: str, file_idx: int,
                 char_span: tuple[int, int], threshold: float, top_k: int):
    scored = []
    for r in rules:
        if r.file_idx != r.ANY_FILE_IDX and r.file_idx != file_idx:
            continue
        rel = float(seek_mdf.rule_relevance(r.raw, r.text, window_text,
                                            source=source, char_span=char_span))
        rel = min(max(rel, 0.0), 1.0)
        if rel >= threshold and rel > 0.0:
            scored.append((rel, r.index))
    scored.sort(reverse=True)
    scored = scored[:top_k]
    return [i for _, i in scored], [w for w, _ in scored]


def build_windows(texts: Sequence[tuple[str, str]], tokenizer, rules: Sequence[Rule],
                  *, max_length: int, stride: int, threshold: float, top_k: int,
                  num_classes: int, with_labels: bool,
                  references: Optional[Sequence[Any]] = None) -> list[Window]:
    windows: list[Window] = []
    for file_idx, (source, text) in enumerate(texts):
        enc = tokenizer(text, max_length=max_length, stride=stride, truncation=True,
                        return_overflowing_tokens=True, return_offsets_mapping=True,
                        return_special_tokens_mask=True)
        reference = references[file_idx] if references else None
        for w_id, ids in enumerate(enc["input_ids"]):
            offsets = [tuple(o) for o in enc["offset_mapping"][w_id]]
            special = [bool(s) for s in enc["special_tokens_mask"][w_id]]
            real = [o for o, s in zip(offsets, special) if not s]
            if not real:
                continue
            span = (min(o[0] for o in real), max(o[1] for o in real))
            win = Window(source, w_id, span, list(ids), offsets, special)
            if rules:
                win.rule_ids, win.rule_weights = select_rules(
                    rules, text[span[0]:span[1]], source, file_idx, span, threshold, top_k)
            if with_labels:
                encoded = {"input_ids": win.input_ids, "offset_mapping": offsets,
                           "special_tokens_mask": special,
                           "tokens": tokenizer.convert_ids_to_tokens(win.input_ids)}
                labels = seek_mdf.span_class_vec(encoded, text, source=source,
                                                 reference=reference,
                                                 num_classes=num_classes)
                if len(labels) != len(ids):
                    raise ValueError(f"span_class_vec returned {len(labels)} vectors "
                                     f"for {len(ids)} tokens ({source}, window {w_id})")
                win.labels = [tuple(map(float, v)) for v in labels]
            windows.append(win)
    #Add mock rules to teach the model about field-tag-to-label correspondence
    #TODO: make k a bit greater but filter out mock rules for unused classes
    random_windows = random.choices(windows, k=1)
    if with_labels and rules:
        for i, rule in enumerate(filter(lambda rule: rule.file_idx == Rule.MOCK_FILE_IDX, rules), start = 1):
                print ("Rule", i, ":", rule)
                for orig_win in random_windows:
                    win = copy.copy(orig_win)
                    win.rule_ids = [rule.index]
                    win.rule_weights = [1.0]
                    win.labels = len(win.labels)*[[0.]*i + [1.0] + [0.]*(encode_mdf.num_classes()-1-i)]
                    windows.append(win)

    print (len(windows), "windows in total")
    return windows


# --------------------------------------------------------------------------- #
# Batching
# --------------------------------------------------------------------------- #
class WindowDataset(torch.utils.data.Dataset):
    def __init__(self, windows: list[Window]):
        self.windows = windows

    def __len__(self):
        return len(self.windows)

    def __getitem__(self, i):
        return self.windows[i]


def make_collate(pad_id: int, num_classes: int):
    def collate(batch: list[Window]):
        T = max(len(w.input_ids) for w in batch)
        B = len(batch)
        input_ids = torch.full((B, T), pad_id, dtype=torch.long)
        attention = torch.zeros((B, T), dtype=torch.long)
        token_mask = torch.zeros((B, T), dtype=torch.bool)   # real, non-special tokens
        labels = torch.zeros((B, T, num_classes), dtype=torch.float)
        has_labels = all(w.labels is not None for w in batch)
        for b, w in enumerate(batch):
            n = len(w.input_ids)
            input_ids[b, :n] = torch.tensor(w.input_ids)
            attention[b, :n] = 1
            token_mask[b, :n] = ~torch.tensor(w.special)
            if has_labels:
                labels[b, :n] = torch.tensor(w.labels)
        return {
            "input_ids": input_ids,
            "attention_mask": attention,
            "token_mask": token_mask,
            "labels": labels if has_labels else None,
            "rule_ids": [w.rule_ids for w in batch],
            "rule_weights": [w.rule_weights for w in batch],
            "windows": batch,
        }
    return collate
