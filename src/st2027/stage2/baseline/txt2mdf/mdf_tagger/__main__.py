"""python -m mdf_tagger {train,test,predict} ...

Examples
  python -m mdf_tagger train   --dict d1.txt d2.txt --gold g1.mdf g2.mdf --rules rules.json \
                               --encoder-mode lora --save ckpt/ --dev-dict d3.txt --dev-gold g3.mdf
  python -m mdf_tagger test    --dict d4.txt --gold g4.mdf --rules rules.json --load ckpt/
  python -m mdf_tagger predict --dict new.txt --rules rules.json --load ckpt/ --out preds/
  python -m mdf_tagger predict --dict new.txt --rules rules.json --hub-download user/mdf-tagger
"""
from __future__ import annotations

import argparse
from dataclasses import fields

from . import engine
from .model import TaggerConfig


def _cfg_args(p: argparse.ArgumentParser):
    g = p.add_argument_group("model configuration (ignored when --load/--hub-download)")
    d = TaggerConfig()
    g.add_argument("--model-name", default=d.model_name)
    g.add_argument("--encoder-mode", choices=["frozen", "lora"], default=d.encoder_mode)
    g.add_argument("--lora-r", type=int, default=d.lora_r)
    g.add_argument("--lora-alpha", type=int, default=d.lora_alpha)
    g.add_argument("--lora-dropout", type=float, default=d.lora_dropout)
    g.add_argument("--lora-targets", nargs="+", default=d.lora_targets)
    g.add_argument("--attn-implementation", default=d.attn_implementation)
    g.add_argument("--gradient-checkpointing", action="store_true")
    g.add_argument("--max-length", type=int, default=d.max_length)
    g.add_argument("--stride", type=int, default=d.stride)
    g.add_argument("--max-rule-tokens", type=int, default=d.max_rule_tokens)
    g.add_argument("--rules-top-k", type=int, default=d.rules_top_k)
    g.add_argument("--relevance-threshold", type=float, default=d.relevance_threshold)
    g.add_argument("--cross-heads", type=int, default=d.cross_heads)
    g.add_argument("--dropout", type=float, default=d.dropout)
    g.add_argument("--objective", choices=["softmax", "sigmoid"], default=d.objective)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mdf_tagger")
    ap.add_argument("mode", choices=["train", "test", "predict"])
    ap.add_argument("--dict", nargs="+", required=True, help="dictionary text/markup files")
    ap.add_argument("--gold", nargs="+", help="per-file references passed to span_class_vec")
    ap.add_argument("--rules", required=True, help="JSON rules file")
    ap.add_argument("--per-dictionary-rules", nargs="+", help="per-dictionary JSON rules file")
    ap.add_argument("--load", help="checkpoint file or directory to start from")
    ap.add_argument("--hub-download", metavar="REPO_ID", help="download checkpoint from HF Hub")
    ap.add_argument("--save", help="checkpoint path/dir to write (train)")
    ap.add_argument("--hub-upload", metavar="REPO_ID", help="upload saved checkpoint to HF Hub")
    ap.add_argument("--dev-dict", nargs="+")
    ap.add_argument("--dev-gold", nargs="+")
    ap.add_argument("--out", default="predictions", help="output dir (predict)")
    ap.add_argument("--report", help="JSON report path (test)")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch-size", type=int, default=4)
    ap.add_argument("--lr", type=float, default=2e-4, help="head learning rate")
    ap.add_argument("--lora-lr", type=float, default=1e-4)
    ap.add_argument("--grad-accum", type=int, default=1)
    ap.add_argument("--seed", type=int, default=13)
    _cfg_args(ap)
    a = ap.parse_args(argv)

    if a.gold and len(a.gold) != len(a.dict):
        ap.error("--gold must list one reference per --dict file")
    if a.per_dictionary_rules and len(a.per_dictionary_rules) != len(a.dict):
        ap.error("--per-dictionary-rules must list one rule file per --dict file")
    if a.mode in ("train", "test") and not a.gold:
        print("note: no --gold given; span_class_vec will receive reference=None")

    device = engine.device_auto()
    ckpt_path = engine.download(a.hub_download) if a.hub_download else a.load
    if ckpt_path:
        ckpt = engine.read_checkpoint(ckpt_path)
        cfg = engine.config_from_checkpoint(ckpt)
    else:
        if a.mode != "train":
            ap.error("test/predict need --load or --hub-download")
        names = {f.name for f in fields(TaggerConfig)}
        cfg = TaggerConfig(**{k: v for k, v in vars(a).items() if k in names})

    model, tokenizer, rules = engine.build(cfg, a.rules, a.per_dictionary_rules, device)
    if ckpt_path:
        model.load_trainable_state(ckpt["state"])

    if a.mode == "train":
        engine.train(model, tokenizer, rules, a.dict, train_refs=a.gold,
                     dev_paths=a.dev_dict, dev_refs=a.dev_gold, epochs=a.epochs,
                     batch_size=a.batch_size, lr=a.lr, lora_lr=a.lora_lr,
                     grad_accum=a.grad_accum, seed=a.seed, save_to=a.save, device=device)
        if a.hub_upload:
            if not a.save:
                ap.error("--hub-upload requires --save")
            engine.upload(a.save, a.hub_upload)
    elif a.mode == "test":
        engine.test(model, tokenizer, rules, a.dict, references=a.gold,
                    batch_size=a.batch_size, device=device, report=a.report)
    else:
        engine.predict(model, tokenizer, rules, a.dict, a.out,
                       batch_size=a.batch_size, device=device)


if __name__ == "__main__":
    main()
