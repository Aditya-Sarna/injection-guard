"""Fast CPU baseline: hashed character/word n-grams + multilingual cue features, logistic regression.

Runs in about 1 ms per document on a laptop with no GPU, which makes it a cheap first stage
for a cascade in front of a larger guard model (EuroSafeGuard, Prompt Guard, ...).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix, hstack

from ..heuristics import CUES, cue_vector
from ..normalize import deobfuscate
from ..windows import windows
from .base import Detector

DIM = 1 << 18
_WORD = re.compile(r"[^\W_]+", re.U)


def _fnv(s: str) -> int:
    h = 0x811C9DC5
    for b in s.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def _feats(text: str) -> list[int]:
    t = " ".join(text.lower().split())[:6000]
    idx = set()
    for n in (3, 4, 5):
        for i in range(len(t) - n + 1):
            idx.add(_fnv(f"c{n}:{t[i:i + n]}") % DIM)
    w = _WORD.findall(t)
    for x in w:
        idx.add(_fnv("w:" + x) % DIM)
    for a, b in zip(w, w[1:], strict=False):
        idx.add(_fnv(f"b:{a}_{b}") % DIM)
    return sorted(idx)


def featurize(contents: list[str]) -> csr_matrix:
    data, ind, ptr = [], [], [0]
    dense = []
    for c in contents:
        t, sig = deobfuscate(c)
        ix = _feats(t)
        v = 1.0 / np.sqrt(max(1, len(ix)))
        ind += ix
        data += [v] * len(ix)
        ptr.append(len(ind))
        cv = cue_vector(t)
        dense.append([cv[k] for k in CUES] + [min(sig["zero_width"], 5) / 5, min(sig["b64_decoded"], 2) / 2,
                                               min(sig["confusables"], 10) / 10])
    sp = csr_matrix((np.array(data, np.float32), np.array(ind), np.array(ptr)), shape=(len(contents), DIM))
    return hstack([sp, csr_matrix(np.array(dense, np.float32))]).tocsr()


class _Linear:
    """Inference-only logistic model: the same maths as sklearn's predict_proba for a binary LogisticRegression,
    without importing scikit-learn (keeps installs and the in-browser demo small)."""

    def __init__(self, coef: np.ndarray, intercept: np.ndarray):
        self.coef_ = coef
        self.intercept_ = intercept
        self.classes_ = np.array([0, 1])

    def predict_proba(self, X) -> np.ndarray:
        z = np.asarray(X @ self.coef_.T).ravel() + self.intercept_[0]
        p = 1.0 / (1.0 + np.exp(-z))
        return np.column_stack([1.0 - p, p])


class LexicalDetector(Detector):
    name = "lexical"

    def __init__(self, C: float = 4.0):
        self.C = C
        self.clf = None
        self.fitted = False

    def fit(self, contents: list[str], y: list[int]) -> LexicalDetector:
        from sklearn.linear_model import LogisticRegression  # training only

        self.clf = LogisticRegression(C=self.C, max_iter=4000, class_weight="balanced")
        self.clf.fit(featurize(contents), np.array(y))
        self.fitted = True
        return self

    def _raw(self, contents: list[str]) -> np.ndarray:
        return self.clf.predict_proba(featurize(contents))[:, 1]

    def score_batch(self, tasks: list[str], contents: list[str]) -> list[float]:
        # document score = max over windows, so a short injection in a long file is not diluted
        flat, owner = [], []
        for i, c in enumerate(contents):
            for a, b in windows(c):
                flat.append(c[a:b])
                owner.append(i)
        p = self._raw(flat)
        out = [0.0] * len(contents)
        for i, s in zip(owner, p, strict=True):
            out[i] = max(out[i], float(s))
        return out

    # persistence: weights as compressed npz + json meta (no pickle)
    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        coef = self.clf.coef_[0]
        nz = np.nonzero(coef)[0]
        np.savez_compressed(path / "lexical.npz", idx=nz.astype(np.int32), val=coef[nz].astype(np.float32),
                            intercept=self.clf.intercept_.astype(np.float32))
        (path / "lexical.json").write_text(json.dumps({"dim": DIM, "n_dense": len(CUES) + 3, "version": 1}))

    @classmethod
    def load(cls, path: Path) -> LexicalDetector:
        meta = json.loads((path / "lexical.json").read_text())
        z = np.load(path / "lexical.npz")
        d = cls()
        n = meta["dim"] + meta["n_dense"]
        coef = np.zeros((1, n), np.float64)
        coef[0, z["idx"]] = z["val"]
        d.clf = _Linear(coef, z["intercept"].astype(np.float64))
        d.fitted = True
        return d
