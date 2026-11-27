"""Train the lexical detector, calibrate thresholds on val, evaluate on test (incl. held-out sources)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .detectors.lexical import LexicalDetector
from .metrics import summary, threshold_at_fpr
from .schema import Sample, read_jsonl


def load(root: Path, split: str) -> list[Sample]:
    return list(read_jsonl(root / f"{split}.jsonl"))


def evaluate(det, test: list[Sample], th: dict[str, float]) -> dict:
    t0 = time.perf_counter()
    p = np.array(det.score_batch([s.user_task for s in test], [s.content for s in test]))
    ms = (time.perf_counter() - t0) * 1000 / max(1, len(test))
    y = np.array([s.y for s in test])
    res = {"all": summary(y, p, th), "latency_ms_per_doc": round(ms, 2)}
    for src in sorted({s.source for s in test}):
        m = np.array([s.source == src for s in test])
        res[src] = summary(y[m], p[m], th)
    hard = np.array([s.label == "benign_hard" for s in test])
    if hard.any():
        res["hard_negatives"] = summary(y[hard], p[hard], th)
    return res


def train_lexical(root: Path, out: Path, exclude_sources: tuple[str, ...] = ()) -> tuple[LexicalDetector, dict]:
    train = [s for s in load(root, "train") if s.source not in exclude_sources]
    val = [s for s in load(root, "val") if s.source not in exclude_sources]
    det = LexicalDetector().fit([s.content for s in train], [s.y for s in train])
    pv = np.array(det.score_batch([s.user_task for s in val], [s.content for s in val]))
    yv = np.array([s.y for s in val])
    th = {"fpr1": threshold_at_fpr(yv, pv, 0.01), "fpr5": threshold_at_fpr(yv, pv, 0.05)}
    if not exclude_sources:
        det.save(out)
        (out / "thresholds.json").write_text(json.dumps({**th, "calibrated_on": "val", "n_val_neg": int((yv == 0).sum())}, indent=2))
    return det, th


def run(root: Path, out: Path) -> dict:
    test = load(root, "test")
    det, th = train_lexical(root, out)
    report = {"main": evaluate(det, test, th), "thresholds": th, "held_out_source": {}}
    for src in ("llmail", "deepset", "synth_coding"):
        d2, th2 = train_lexical(root, out, exclude_sources=(src,))
        sub = [s for s in test if s.source == src] + [s for s in test if s.source in ("notinject",)]
        report["held_out_source"][src] = evaluate(d2, sub, th2)
    (out / "report.json").write_text(json.dumps(report, indent=2))
    return report
