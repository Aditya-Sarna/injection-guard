from __future__ import annotations

import numpy as np
from sklearn.metrics import roc_auc_score


def threshold_at_fpr(y: np.ndarray, p: np.ndarray, fpr: float) -> float:
    neg = np.sort(p[y == 0])
    if len(neg) == 0:
        return 0.5
    k = int(np.ceil((1 - fpr) * len(neg))) - 1
    return float(neg[min(max(k, 0), len(neg) - 1)]) + 1e-9


def summary(y: np.ndarray, p: np.ndarray, thresholds: dict[str, float]) -> dict:
    out: dict = {"n": int(len(y)), "pos": int(y.sum())}
    if 0 < y.sum() < len(y):
        out["auroc"] = round(float(roc_auc_score(y, p)), 4)
    for name, t in thresholds.items():
        pred = p >= t
        out[f"tpr@{name}"] = round(float(pred[y == 1].mean()), 4) if y.sum() else None
        out[f"fpr@{name}"] = round(float(pred[y == 0].mean()), 4) if (y == 0).sum() else None
    return out
