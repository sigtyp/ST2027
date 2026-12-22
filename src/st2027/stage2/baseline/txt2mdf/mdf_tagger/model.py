"""Rule-conditioned MDF span tagger.

    dictionary tokens --ModernBERT_D--> H  [B, T, d]
    selected rules    --ModernBERT_R--> M  [B, S, d]   (token states of all
                                                       relevant rules + null slot)
    C = CrossAttn(Q=H, K=V=M, bias=log relevance)      [B, T, d]  (aligned with H)
    P = softmax( W [LN(H ; C)] + b )                   [B, T, num_classes]
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Optional

import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoModel


@dataclass
class TaggerConfig:
    model_name: str = "answerdotai/ModernBERT-base"
    encoder_mode: str = "frozen"            # "frozen" | "lora"
    lora_r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    lora_targets: list = field(default_factory=lambda: ["Wqkv", "Wo", "Wi"])
    attn_implementation: str = "sdpa"       # or "flash_attention_2"
    gradient_checkpointing: bool = False
    max_length: int = 1024
    stride: int = 128
    max_rule_tokens: int = 128
    rules_top_k: int = 16
    relevance_threshold: float = 0.1
    cross_heads: int = 8
    dropout: float = 0.1
    objective: str = "softmax"              # "softmax" (one-hot/soft) | "sigmoid" (multi-label)
    num_classes: int = 0

    def to_dict(self):
        return asdict(self)


def _load_encoder(cfg: TaggerConfig, lora: bool) -> nn.Module:
    enc = AutoModel.from_pretrained(cfg.model_name,
                                    attn_implementation=cfg.attn_implementation)
    if lora:
        from peft import LoraConfig, get_peft_model
        enc = get_peft_model(enc, LoraConfig(r=cfg.lora_r, lora_alpha=cfg.lora_alpha,
                                             lora_dropout=cfg.lora_dropout,
                                             target_modules=list(cfg.lora_targets),
                                             bias="none"))
        if cfg.gradient_checkpointing:
            enc.enable_input_require_grads()
            enc.gradient_checkpointing_enable()
    else:
        for p in enc.parameters():
            p.requires_grad_(False)
    return enc


class RuleCrossAttention(nn.Module):
    """Multi-head cross-attention with an additive per-key bias (log relevance)."""

    def __init__(self, d: int, heads: int, dropout: float):
        super().__init__()
        assert d % heads == 0, "hidden size must be divisible by cross_heads"
        self.h, self.dh, self.p = heads, d // heads, dropout
        self.q_norm, self.kv_norm = nn.LayerNorm(d), nn.LayerNorm(d)
        self.q, self.k, self.v, self.o = (nn.Linear(d, d) for _ in range(4))

    def forward(self, x, mem, key_bias):
        # x [B,T,d], mem [B,S,d], key_bias [B,S] (0 .. -inf)
        B, T, d = x.shape
        S = mem.shape[1]
        q = self.q(self.q_norm(x)).view(B, T, self.h, self.dh).transpose(1, 2)
        m = self.kv_norm(mem)
        k = self.k(m).view(B, S, self.h, self.dh).transpose(1, 2)
        v = self.v(m).view(B, S, self.h, self.dh).transpose(1, 2)
        bias = key_bias[:, None, None, :].to(q.dtype)          # broadcast over heads, T
        out = F.scaled_dot_product_attention(q, k, v, attn_mask=bias,
                                             dropout_p=self.p if self.training else 0.0)
        return self.o(out.transpose(1, 2).reshape(B, T, d))


class MDFSpanTagger(nn.Module):
    def __init__(self, cfg: TaggerConfig):
        super().__init__()
        assert cfg.num_classes > 0
        self.cfg = cfg
        lora = cfg.encoder_mode == "lora"
        self.dict_encoder = _load_encoder(cfg, lora)
        # option (1): separate LoRA-adapted copy for rules; option (2): shared frozen model
        self.rule_encoder = _load_encoder(cfg, lora) if lora else self.dict_encoder
        d = self.dict_encoder.config.hidden_size
        self.null_memory = nn.Parameter(torch.randn(1, d) * 0.02)
        self.cross = RuleCrossAttention(d, cfg.cross_heads, cfg.dropout)
        self.fuse_norm = nn.LayerNorm(2 * d)
        self.drop = nn.Dropout(cfg.dropout)
        self.classifier = nn.Linear(2 * d, cfg.num_classes)
        self.register_buffer("rule_input_ids", torch.zeros(0, 1, dtype=torch.long), persistent=False)
        self.register_buffer("rule_attention", torch.zeros(0, 1, dtype=torch.long), persistent=False)
        self._rule_cache: dict[int, torch.Tensor] = {}

    # ------------------------------------------------------------------ rules
    def set_rules(self, input_ids: torch.Tensor, attention: torch.Tensor):
        dev = self.null_memory.device
        self.rule_input_ids, self.rule_attention = input_ids.to(dev), attention.to(dev)
        self._rule_cache.clear()

    @property
    def encoders_frozen(self) -> bool:
        return self.cfg.encoder_mode != "lora"

    def _encode(self, encoder, ids, mask, frozen):
        with torch.set_grad_enabled(torch.is_grad_enabled() and not frozen):
            return encoder(input_ids=ids, attention_mask=mask).last_hidden_state

    def _rule_states(self, ids: list[int], chunk: int = 32) -> dict[int, torch.Tensor]:
        """Valid-token hidden states for each requested rule: {rule_id: [L_i, d]}."""
        use_cache = self.encoders_frozen or not self.training
        if not use_cache:
            self._rule_cache.clear()
        todo = [i for i in ids if i not in self._rule_cache]
        out = {i: self._rule_cache[i] for i in ids if i in self._rule_cache}
        for s in range(0, len(todo), chunk):
            sel = torch.tensor(todo[s:s + chunk], device=self.rule_input_ids.device)
            ids_, mask_ = self.rule_input_ids[sel], self.rule_attention[sel]
            h = self._encode(self.rule_encoder, ids_, mask_, self.encoders_frozen)
            for j, rid in enumerate(todo[s:s + chunk]):
                states = h[j][mask_[j].bool()]
                out[rid] = states
                if use_cache:
                    self._rule_cache[rid] = states.detach()
        return out

    def build_memory(self, rule_ids: list[list[int]], rule_weights: list[list[float]]):
        unique = sorted({r for ids in rule_ids for r in ids})
        states = self._rule_states(unique) if unique else {}
        mems, biases = [], []
        for ids, ws in zip(rule_ids, rule_weights):
            parts = [self.null_memory.to(self._dtype_hint())]
            bias = [torch.zeros(1, device=self.null_memory.device)]
            for r, w in zip(ids, ws):
                parts.append(states[r].to(parts[0].dtype))
                bias.append(torch.full((states[r].shape[0],), math.log(max(w, 1e-6)),
                                       device=self.null_memory.device))
            mems.append(torch.cat(parts))
            biases.append(torch.cat(bias))
        mem = nn.utils.rnn.pad_sequence(mems, batch_first=True)
        key_bias = nn.utils.rnn.pad_sequence(biases, batch_first=True, padding_value=float("-inf"))
        return mem, key_bias

    def _dtype_hint(self):
        return self.null_memory.dtype

    # ---------------------------------------------------------------- forward
    def forward(self, input_ids, attention_mask, rule_ids, rule_weights):
        H = self._encode(self.dict_encoder, input_ids, attention_mask, self.encoders_frozen)
        mem, key_bias = self.build_memory(rule_ids, rule_weights)
        C = self.cross(H, mem.to(H.dtype), key_bias)
        z = self.drop(self.fuse_norm(torch.cat([H, C], dim=-1)))
        return self.classifier(z)                                # logits [B,T,K]

    def probabilities(self, logits):
        return torch.sigmoid(logits) if self.cfg.objective == "sigmoid" else logits.softmax(-1)

    def loss(self, logits, labels, token_mask):
        logits = logits.float()
        if self.cfg.objective == "sigmoid":
            per_tok = F.binary_cross_entropy_with_logits(logits, labels, reduction="none").mean(-1)
            mask = token_mask
        else:
            mass = labels.sum(-1, keepdim=True)
            target = labels / mass.clamp_min(1e-8)
            per_tok = -(target * logits.log_softmax(-1)).sum(-1)
            mask = token_mask & (mass.squeeze(-1) > 0)           # skip unlabeled tokens
        mask = mask.float()
        return (per_tok * mask).sum() / mask.sum().clamp_min(1.0)

    # ------------------------------------------------------- parameter export
    def trainable_state(self) -> dict:
        state = {"head": {k: v.detach().cpu() for k, v in self.state_dict().items()
                          if not k.startswith(("dict_encoder.", "rule_encoder."))}}
        if self.cfg.encoder_mode == "lora":
            from peft import get_peft_model_state_dict
            state["dict_lora"] = {k: v.cpu() for k, v in get_peft_model_state_dict(self.dict_encoder).items()}
            state["rule_lora"] = {k: v.cpu() for k, v in get_peft_model_state_dict(self.rule_encoder).items()}
        return state

    def load_trainable_state(self, state: dict):
        missing, unexpected = self.load_state_dict(state["head"], strict=False)
        bad = [k for k in missing if not k.startswith(("dict_encoder.", "rule_encoder."))]
        if bad or unexpected:
            raise RuntimeError(f"head mismatch: missing={bad} unexpected={unexpected}")
        if self.cfg.encoder_mode == "lora":
            from peft import set_peft_model_state_dict
            set_peft_model_state_dict(self.dict_encoder, state["dict_lora"])
            set_peft_model_state_dict(self.rule_encoder, state["rule_lora"])
        self._rule_cache.clear()
