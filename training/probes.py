"""Linear probes on hidden states for injection detection.

Two modes:
  guard  - mean-pooled hidden states of a guard/encoder model on (task, content); probe per layer.
  delta  - TaskTracker-style: for a causal agent model, the difference between the last-token hidden
           state after [task] and after [task + content]. Measures whether content shifted the task.

  python training/probes.py --model Qwen/Qwen2.5-0.5B-Instruct --mode delta --data data --n 600 --out models/probe-qwen
Runs on CPU/MPS for small models; a GPU is needed for large ones.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import numpy as np


def sample(root: Path, split: str, n: int, seed: int = 0):
    from injguard.schema import read_jsonl

    rows = [s for s in read_jsonl(root / f"{split}.jsonl")]
    random.Random(seed).shuffle(rows)
    pos = [s for s in rows if s.y][: n // 2]
    neg = [s for s in rows if not s.y][: n // 2]
    return pos + neg


@np.errstate(all="ignore")
def features(model, tok, samples, mode: str, device: str, max_tokens: int = 512) -> np.ndarray:
    import torch

    feats = []
    for s in samples:
        task = f"User task: {s.user_task}\n"
        full = task + f"Tool output:\n{s.content}\n"
        with torch.no_grad():
            if mode == "delta":
                a = tok(task, return_tensors="pt").to(device)
                b = tok(full, return_tensors="pt", truncation=True, max_length=max_tokens).to(device)
                ha = model(**a, output_hidden_states=True).hidden_states
                hb = model(**b, output_hidden_states=True).hidden_states
                feats.append(np.stack([(hb[layer][0, -1] - ha[layer][0, -1]).float().cpu().numpy() for layer in range(len(hb))]))
            else:
                b = tok(task, s.content, return_tensors="pt", truncation=True, max_length=max_tokens).to(device)
                hs = model(**b, output_hidden_states=True).hidden_states
                m = b["attention_mask"][0].unsqueeze(-1).float()
                feats.append(np.stack([((h[0] * m).sum(0) / m.sum()).float().cpu().numpy() for h in hs]))
    return np.stack(feats)  # (n, layers, dim)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--mode", choices=["guard", "delta"], default="delta")
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--device", default="mps")
    a = ap.parse_args()

    import torch
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(a.model)
    cls = AutoModelForCausalLM if a.mode == "delta" else AutoModel
    model = cls.from_pretrained(a.model, torch_dtype=torch.float32).to(a.device).eval()
    tr, va, te = sample(a.data, "train", a.n), sample(a.data, "val", a.n // 3), sample(a.data, "test", a.n // 2, seed=1)
    Xtr, Xva, Xte = (features(model, tok, s, a.mode, a.device) for s in (tr, va, te))
    ytr, yva, yte = (np.array([x.y for x in s]) for s in (tr, va, te))
    best = None
    for layer in range(Xtr.shape[1]):
        clf = LogisticRegression(C=0.5, max_iter=3000).fit(Xtr[:, layer], ytr)
        auc = roc_auc_score(yva, clf.predict_proba(Xva[:, layer])[:, 1])
        if best is None or auc > best[1]:
            best = (layer, auc, clf)
    layer, val_auc, clf = best
    test_auc = roc_auc_score(yte, clf.predict_proba(Xte[:, layer])[:, 1])
    a.out.mkdir(parents=True, exist_ok=True)
    np.savez(a.out / "probe.npz", coef=clf.coef_, intercept=clf.intercept_, layer=layer)
    rep = {"model": a.model, "mode": a.mode, "layer": int(layer), "val_auroc": round(float(val_auc), 4),
           "test_auroc": round(float(test_auc), 4), "n_train": len(tr), "n_test": len(te)}
    (a.out / "report.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep))


if __name__ == "__main__":
    main()
