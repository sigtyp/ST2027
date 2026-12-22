from __future__ import annotations

import json
import random
from collections import defaultdict
from contextlib import nullcontext
from pathlib import Path
from typing import Optional, Sequence

import torch
from torch.utils.data import DataLoader
from transformers import AutoTokenizer, get_linear_schedule_with_warmup
import tensorflow as tf

import mdf_process.encode_mdf  as encode_mdf

from .data import (WindowDataset, build_windows, load_rules, make_collate,
                   read_texts, tokenize_rules)
from .model import MDFSpanTagger, TaggerConfig

CKPT_NAME = "mdf_tagger.pt"


# --------------------------------------------------------------------------- #
# Construction / persistence
# --------------------------------------------------------------------------- #
def device_auto() -> torch.device:
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def autocast(device):
    if device.type == "cuda":
        return torch.autocast("cuda", dtype=torch.bfloat16)
    return nullcontext()


def build(cfg: TaggerConfig, rules_path: str, per_dictionary_rule_paths: list, device):
    cfg.num_classes = cfg.num_classes or int(encode_mdf.num_classes())
    tokenizer = AutoTokenizer.from_pretrained(cfg.model_name)
    model = MDFSpanTagger(cfg).to(device)
    rules = load_rules(rules_path,
                       per_dictionary_rule_paths) if rules_path else []
    if rules:
        model.set_rules(*tokenize_rules(rules, tokenizer, cfg.max_rule_tokens))
    return model, tokenizer, rules


def save_checkpoint(model: MDFSpanTagger, path: str | Path, extra: Optional[dict] = None):
    path = Path(path)
    if path.suffix != ".pt":
        path.mkdir(parents=True, exist_ok=True)
        path = path / CKPT_NAME
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"config": model.cfg.to_dict(), "state": model.trainable_state(),
                "extra": extra or {}}, path)
    path.with_suffix(".json").write_text(json.dumps(model.cfg.to_dict(), indent=2))
    return path


def read_checkpoint(path: str | Path) -> dict:
    path = Path(path)
    if path.is_dir():
        path = path / CKPT_NAME
    return torch.load(path, map_location="cpu", weights_only=True)


def config_from_checkpoint(ckpt: dict) -> TaggerConfig:
    cfg = TaggerConfig(**ckpt["config"])
    expected = int(encode_mdf.num_classes())
    if cfg.num_classes != expected:
        raise ValueError(f"checkpoint has {cfg.num_classes} classes, "
                         f"encode_mdf.num_classes() = {expected}")
    return cfg


def upload(path: str | Path, repo_id: str, private: bool = True):
    """Upload a checkpoint (and its JSON config) to the Hugging Face Hub."""
    from huggingface_hub import HfApi
    path = Path(path)
    if path.is_dir():
        path = path / CKPT_NAME
    api = HfApi()
    api.create_repo(repo_id, private=private, exist_ok=True)
    for p in (path, path.with_suffix(".json")):
        if p.exists():
            api.upload_file(path_or_fileobj=str(p), path_in_repo=p.name, repo_id=repo_id)


def download(repo_id: str, local_dir: str | Path = "checkpoints") -> Path:
    from huggingface_hub import hf_hub_download
    return Path(hf_hub_download(repo_id=repo_id, filename=CKPT_NAME, local_dir=str(local_dir)))


# --------------------------------------------------------------------------- #
# Data loaders
# --------------------------------------------------------------------------- #
def make_loader(paths, tokenizer, rules, cfg, *, with_labels, references, batch_size, shuffle):
    windows = build_windows(read_texts(paths), tokenizer, rules,
                            max_length=cfg.max_length, stride=cfg.stride,
                            threshold=cfg.relevance_threshold, top_k=cfg.rules_top_k,
                            num_classes=cfg.num_classes, with_labels=with_labels,
                            references=references)
    return DataLoader(WindowDataset(windows), batch_size=batch_size, shuffle=shuffle,
                      collate_fn=make_collate(tokenizer.pad_token_id, cfg.num_classes))


def _to(batch, device):
    out = dict(batch)
    for k in ("input_ids", "attention_mask", "token_mask", "labels"):
        if out.get(k) is not None:
            out[k] = out[k].to(device)
    return out


def _forward(model, batch):
    return model(batch["input_ids"], batch["attention_mask"],
                 batch["rule_ids"], batch["rule_weights"])


# --------------------------------------------------------------------------- #
# Training
# --------------------------------------------------------------------------- #
def train(model, tokenizer, rules, train_paths, *, train_refs=None, dev_paths=None,
          dev_refs=None, epochs=3, batch_size=4, lr=2e-4, lora_lr=1e-4,
          weight_decay=0.01, warmup=0.06, grad_accum=1, clip=1.0, seed=13,
          save_to=None, device=None, log_every=50):
    device = device or device_auto()
    random.seed(seed); torch.manual_seed(seed)
    cfg = model.cfg
    loader = make_loader(train_paths, tokenizer, rules, cfg, with_labels=True,
                         references=train_refs, batch_size=batch_size, shuffle=True)
    dev_loader = (make_loader(dev_paths, tokenizer, rules, cfg, with_labels=True,
                              references=dev_refs, batch_size=batch_size, shuffle=False)
                  if dev_paths else None)

    enc_params = [p for n, p in model.named_parameters()
                  if p.requires_grad and n.startswith(("dict_encoder.", "rule_encoder."))]
    head_params = [p for n, p in model.named_parameters()
                   if p.requires_grad and not n.startswith(("dict_encoder.", "rule_encoder."))]
    groups = [{"params": head_params, "lr": lr}]
    if enc_params:
        groups.append({"params": enc_params, "lr": lora_lr})
    opt = torch.optim.AdamW(groups, weight_decay=weight_decay)
    total = max(1, epochs * len(loader) // grad_accum)
    sched = get_linear_schedule_with_warmup(opt, int(warmup * total), total)

    best, history = -1.0, []
    for epoch in range(1, epochs + 1):
        model.train()
        running, step = 0.0, 0
        for i, batch in enumerate(loader, 1):
            batch = _to(batch, device)
            with autocast(device):
                logits = _forward(model, batch)
            loss = model.loss(logits, batch["labels"], batch["token_mask"]) / grad_accum
            loss.backward()
            running += loss.item() * grad_accum
            if i % grad_accum == 0 or i == len(loader):
                torch.nn.utils.clip_grad_norm_([p for g in groups for p in g["params"]], clip)
                opt.step(); sched.step(); opt.zero_grad(set_to_none=True)
                step += 1
            if i % log_every == 0:
                print(f"epoch {epoch} batch {i}/{len(loader)} loss {running / i:.4f}")
        record = {"epoch": epoch, "train_loss": running / max(1, len(loader))}
        if dev_loader is not None:
            record.update({f"dev_{k}": v for k, v in
                           evaluate(model, dev_loader, device)["summary"].items()})
        history.append(record)
        print(json.dumps(record))
        score = record.get("dev_accuracy", -record["train_loss"])
        if save_to and (dev_loader is None or score > best):
            best = score
            save_checkpoint(model, save_to, extra={"history": history})
    return history


# --------------------------------------------------------------------------- #
# Testing
# --------------------------------------------------------------------------- #
def _correct(model, probs, labels):
    if model.cfg.objective == "sigmoid":
        return ((probs > 0.5) == (labels > 0.5)).all(-1)
    return probs.argmax(-1) == labels.argmax(-1)


@torch.no_grad()
def evaluate(model, loader, device=None):
    """Token-level accuracy (percentage of correctly classified tokens) + per-class stats."""
    device = device or device_auto()
    model.eval()
    K = model.cfg.num_classes
    conf_matrix = torch.zeros(K, K, dtype=torch.long)
    correct = total = 0
    tp, fp, fn, support = (torch.zeros(K, dtype=torch.long) for _ in range(4))
    for batch in loader:
        batch = _to(batch, device)
        with autocast(device):
            logits = _forward(model, batch)
        probs = model.probabilities(logits.float())
        labels = batch["labels"]
        mask = batch["token_mask"]
        if model.cfg.objective != "sigmoid":
            mask = mask & (labels.sum(-1) > 0)
        ok = _correct(model, probs, labels) & mask
        correct += ok.sum().item(); total += mask.sum().item()
        transp_shape = probs.shape[:-1] + (1, K)
        straight_shape = probs.shape[:-1] + (K, 1)
        if model.cfg.objective == "sigmoid":
            pred = (probs > 0.5) & mask[..., None]
            gold = (labels > 0.5) & mask[..., None]
        else:
            pred = torch.nn.functional.one_hot(probs.argmax(-1), K).bool() & mask[..., None]
            gold = torch.nn.functional.one_hot(labels.argmax(-1), K).bool() & mask[..., None]
        tp += (pred & gold).sum((0, 1)).cpu(); fp += (pred & ~gold).sum((0, 1)).cpu()
        fn += (~pred & gold).sum((0, 1)).cpu(); support += gold.sum((0, 1)).cpu()
        print (gold.shape,  pred.reshape(transp_shape).shape)
        print(torch.matmul(gold.reshape(straight_shape).short(), pred.reshape(transp_shape).short()).shape)
        conf_matrix += torch.matmul(gold.reshape(straight_shape).short(), pred.reshape(transp_shape).short()).sum((0,1)).cpu()

    per_class = []
    f1s = []
    for k in range(K):
        p = tp[k].item() / max(1, (tp[k] + fp[k]).item())
        r = tp[k].item() / max(1, (tp[k] + fn[k]).item())
        f = 2 * p * r / (p + r) if p + r else 0.0
        per_class.append({"class": k, "tag": encode_mdf.field_spec_splited[k][0], "precision": p, "recall": r, "f1": f,
                          "support": support[k].item()})
        if support[k] > 0:
            f1s.append(f)
    summary = {"accuracy": 100.0 * correct / max(1, total), "tokens": total,
               "macro_f1": 100.0 * sum(f1s) / max(1, len(f1s))}
    cmnz = conf_matrix.numpy().nonzero()
    hit_lst= []
    conf_lst = []
    for i, j, v in zip(*cmnz, conf_matrix[cmnz].numpy()):
        (conf_lst if i != j else hit_lst).append({"predicted_tag":  encode_mdf.field_spec_splited[j.item()][0], "golden_tag":  encode_mdf.field_spec_splited[i.item()][0], "count": v.item()})
    return {"summary": summary, "per_class": per_class, "hits": hit_lst, "confusions": conf_lst}


def test(model, tokenizer, rules, paths, references=None, batch_size=4, device=None,
         report: Optional[str] = None):
    loader = make_loader(paths, tokenizer, rules, model.cfg, with_labels=True,
                         references=references, batch_size=batch_size, shuffle=False)
    result = evaluate(model, loader, device)
    print(f"correctly classified tokens: {result['summary']['accuracy']:.2f}% "
          f"of {result['summary']['tokens']}  (macro-F1 {result['summary']['macro_f1']:.2f})")
    if report:
        Path(report).write_text(json.dumps(result, indent=2))
    return result


# --------------------------------------------------------------------------- #
# Prediction
# --------------------------------------------------------------------------- #
@torch.no_grad()
def predict(model, tokenizer, rules, paths, out_dir, batch_size=4, device=None):
    """Writes <file>.mdfspans.json per input: token probabilities (overlapping windows
    averaged) and contiguous character spans of the arg-max class."""
    device = device or device_auto()
    model.eval()
    loader = make_loader(paths, tokenizer, rules, model.cfg, with_labels=False,
                         references=None, batch_size=batch_size, shuffle=False)
    acc = defaultdict(dict)   # source -> (start,end) -> [sum_probs, count, token]
    for batch in loader:
        windows = batch["windows"]
        batch = _to(batch, device)
        with autocast(device):
            probs = model.probabilities(_forward(model, batch).float()).cpu()
        for b, w in enumerate(windows):
            for t, (off, sp) in enumerate(zip(w.offsets, w.special)):
                if sp or off[0] == off[1]:
                    continue
                slot = acc[w.source].get(off)
                if slot is None:
                    acc[w.source][off] = [probs[b, t].clone(), 1, w.input_ids[t]]
                else:
                    slot[0] += probs[b, t]; slot[1] += 1
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    texts = dict(read_texts(paths))
    for source, slots in acc.items():
        tokens, spans = [], []
        for (s, e), (psum, n, tid) in sorted(slots.items()):
            p = (psum / n).tolist()
            label = int(max(range(len(p)), key=p.__getitem__))
            tokens.append({"start": s, "end": e, "token": tokenizer.convert_ids_to_tokens(tid),
                           "probs": [round(x, 5) for x in p], "label": label})
            if spans and spans[-1]["label"] == label:
                spans[-1]["end"] = e
            else:
                spans.append({"label": label, "start": s, "end": e})
        for sp in spans:
            sp["text"] = texts[source][sp["start"]:sp["end"]]
        target = out_dir / (Path(source).name + ".mdfspans.json")
        target.write_text(json.dumps({"source": source, "spans": spans, "tokens": tokens},
                                     ensure_ascii=False, indent=1))
        print(f"wrote {target}")
        mdf_target = out_dir / (Path(source).name + ".mdf")
        mdf_target.write_text(''.join(encode_mdf.field_spec_splited[sp["label"]][0] + " " + sp["text"] + "\n" for sp in spans if sp["label"]))
        print(f"wrote {mdf_target}")
