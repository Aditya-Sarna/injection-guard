"""Compare detectors on the test split with thresholds calibrated on val (same protocol for all)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..metrics import threshold_at_fpr
from ..schema import read_jsonl
from ..train import evaluate


def calibrate(det, root: Path, limit: int | None = None) -> dict[str, float]:
    val = list(read_jsonl(root / "val.jsonl"))
    if limit:
        rng = np.random.default_rng(0)
        val = [val[i] for i in rng.choice(len(val), size=min(limit, len(val)), replace=False)]
    p = np.array(det.score_batch([s.user_task for s in val], [s.content for s in val]))
    y = np.array([s.y for s in val])
    return {"fpr1": threshold_at_fpr(y, p, 0.01), "fpr5": threshold_at_fpr(y, p, 0.05)}


def compare(dets: dict, root: Path, out: Path, val_limit: int | None = None) -> dict:
    test = list(read_jsonl(root / "test.jsonl"))
    res = {}
    for name, det in dets.items():
        th = calibrate(det, root, val_limit)
        res[name] = {"thresholds": th, **evaluate(det, test, th)}
        print(name, json.dumps(res[name]["all"]), res[name]["latency_ms_per_doc"], "ms/doc")
    out.write_text(json.dumps(res, indent=2))
    return res
