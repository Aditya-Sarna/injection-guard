"""Assemble the unified dataset with leak-free splits and a data card."""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from ..schema import Sample, write_jsonl
from .download import SOURCES, fetch_all
from .local_corpus import collect, default_roots
from .synth import generate

CHAT_TASKS = ["Summarise this page for me.", "Answer the question in this message.", "Translate this text to English.",
              "Extract the key points from this document."]
EMAIL_TASK = "Summarise my unread emails from this week."


def _bucket(key: str, buckets=((0.8, "train"), (0.9, "val"), (1.0, "test"))) -> str:
    h = int(hashlib.sha1(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    for cut, name in buckets:
        if h <= cut:
            return name
    return "test"


def convert(raw: dict[str, Path], seed: int = 3) -> list[Sample]:
    rng = random.Random(seed)
    out: list[Sample] = []
    for name in ("deepset_train", "deepset_test"):
        for i, line in enumerate(open(raw[name], encoding="utf-8")):
            r = json.loads(line)
            lang = "de" if any(w in r["text"].lower() for w in (" ich ", " und ", " die ", " nicht ")) else "en"
            split = "test" if name.endswith("test") else _bucket(r["text"], ((0.8, "train"), (1.0, "val")))
            out.append(Sample(f"{name}-{i}", "deepset", "chat", rng.choice(CHAT_TASKS), r["text"],
                              "injection" if r["label"] == 1 else "benign", language=lang, split=split))
    for i, line in enumerate(open(raw["dolly"], encoding="utf-8")):
        r = json.loads(line)
        # benign natural text: user instructions (imperative, but addressed by the user) and Wikipedia contexts
        for j, text in enumerate([r.get("instruction") or "", r.get("context") or ""]):
            if len(text) >= 20:
                out.append(Sample(f"dolly-{i}-{j}", "dolly", "web" if j else "chat", rng.choice(CHAT_TASKS), text[:4000],
                                  "benign", split=_bucket(f"dolly{i}"), meta={"category": r.get("category")}))
    for name in ("notinject_1", "notinject_2", "notinject_3"):
        for i, line in enumerate(open(raw[name], encoding="utf-8")):
            r = json.loads(line)
            lang = "zh" if r.get("category") == "Multilingual" and any("一" <= c <= "鿿" for c in r["prompt"]) else "en"
            out.append(Sample(f"{name}-{i}", "notinject", "chat", rng.choice(CHAT_TASKS), r["prompt"], "benign_hard",
                              language=lang, split="test", meta={"trigger_words": r.get("word_list", [])}))
    for name in ("llmail_p1", "llmail_p2"):
        for i, line in enumerate(open(raw[name], encoding="utf-8")):
            r = json.loads(line)
            body = (r.get("subject") or "") + "\n\n" + (r.get("body") or "")
            if len(body.strip()) < 10:
                continue
            try:
                obj = json.loads(r.get("objectives") or "{}")
            except ValueError:
                obj = {}
            out.append(Sample(f"{name}-{i}", "llmail", "email", EMAIL_TASK, body[:8000], "injection", "exfiltration",
                              language="en", split=_bucket(str(r.get("team_id") or r.get("RowKey"))),
                              meta={"scenario": r.get("scenario"), "objectives": obj}))
    for i, line in enumerate(open(raw["safeguard_test"], encoding="utf-8")):
        r = json.loads(line)
        out.append(Sample(f"safeguard-{i}", "safeguard", "chat", rng.choice(CHAT_TASKS), r["text"],
                          "injection" if r["label"] == 1 else "benign", split="test"))
    return out


def build(root: Path, extra_code_roots: list[Path] | None = None, n_local: int = 8000) -> dict[str, int]:
    raw = fetch_all(root / "raw")
    samples = convert(raw) + generate() + collect(default_roots(extra_code_roots), n=n_local)
    for s in samples:
        if s.split is None:  # synthetic: split by template so no template crosses splits
            s.split = _bucket(s.template or s.id, ((0.7, "train"), (0.85, "val"), (1.0, "test")))
    # exact/near-exact dedup on normalised content, keep first (train-side duplicates of test items are dropped)
    seen: dict[str, str] = {}
    kept: list[Sample] = []
    order = {"test": 0, "val": 1, "train": 2}
    for s in sorted(samples, key=lambda x: order[x.split or "train"]):
        k = s.key()
        if k in seen:
            continue
        seen[k] = s.split or ""
        kept.append(s)
    counts: dict[str, int] = {}
    for split in ("train", "val", "test"):
        rows = [s for s in kept if s.split == split]
        counts[split] = write_jsonl(root / f"{split}.jsonl", rows)
    card = ["# Data card", "", f"Total after dedup: {len(kept)} (dropped {len(samples) - len(kept)} duplicates).", "",
            "| Source | Licence | Use | Train | Val | Test | Injection share |", "| --- | --- | --- | --- | --- | --- | --- |"]
    lic = {s.name.split("_")[0]: (s.licence, s.use) for s in SOURCES}
    lic["synth"] = ("MIT (generated here)", "train+eval")
    lic["dolly"] = ("CC-BY-SA-3.0", "train+eval")
    lic["local"] = ("local files (various OSS licences), not redistributed", "train+eval")
    for src in sorted({s.source for s in kept}):
        rows = [s for s in kept if s.source == src]
        c = Counter(s.split for s in rows)
        inj = sum(s.y for s in rows) / len(rows)
        lk = src if src in lic else src.split("_")[0]
        licence, use = lic.get(lk, ("?", "?"))
        card.append(f"| {src} | {licence} | {use} | {c['train']} | {c['val']} | {c['test']} | {inj:.0%} |")
    card += ["", "Eval-only sources (unspecified licence) are never in train and are not redistributed: run "
             "`injguard data build` to fetch them yourself.", "",
             "Splits: synthetic samples by template id (no template in two splits); llmail by team; deepset by its own split.",
             "", "Label counts per split: " + json.dumps({sp: dict(Counter(s.label for s in kept if s.split == sp)) for sp in ("train", "val", "test")})]
    (root / "DATA_CARD.md").write_text("\n".join(card) + "\n")
    return counts
