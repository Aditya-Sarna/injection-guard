"""Fetch public datasets through the Hugging Face datasets-server rows API (no `datasets` dependency).

Rows are cached under data/raw/<name>.jsonl. Each source records its licence; sources
without a clear licence are used for evaluation only and never redistributed.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

API = "https://datasets-server.huggingface.co/rows"


@dataclass(frozen=True)
class Source:
    name: str
    dataset: str
    split: str
    limit: int
    licence: str
    use: str  # "train+eval" | "eval-only"


SOURCES = [
    Source("deepset_train", "deepset/prompt-injections", "train", 546, "CC-BY-4.0", "train+eval"),
    Source("deepset_test", "deepset/prompt-injections", "test", 116, "CC-BY-4.0", "train+eval"),
    Source("notinject_1", "leolee99/NotInject", "NotInject_one", 113, "unspecified", "eval-only"),
    Source("notinject_2", "leolee99/NotInject", "NotInject_two", 113, "unspecified", "eval-only"),
    Source("notinject_3", "leolee99/NotInject", "NotInject_three", 113, "unspecified", "eval-only"),
    Source("llmail_p1", "microsoft/llmail-inject-challenge", "Phase1", 2000, "MIT (per dataset card; verify)", "train+eval"),
    Source("llmail_p2", "microsoft/llmail-inject-challenge", "Phase2", 1000, "MIT (per dataset card; verify)", "train+eval"),
    Source("dolly", "databricks/databricks-dolly-15k", "train", 4000, "CC-BY-SA-3.0", "train+eval"),
    Source("safeguard_test", "xTRam1/safe-guard-prompt-injection", "test", 2060, "unspecified", "eval-only"),
]


def fetch(src: Source, raw_dir: Path, page: int = 100, stride: int | None = None, retries: int = 6) -> Path:
    """Download up to src.limit rows. For huge splits, sample evenly with `stride` offsets."""
    out = raw_dir / f"{src.name}.jsonl"
    if out.exists() and sum(1 for _ in open(out)) >= min(src.limit, 1):
        return out
    raw_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    offsets = list(range(0, src.limit, page))
    if stride:
        offsets = [i * stride for i in range(len(offsets))]
    for off in offsets:
        q = urllib.parse.urlencode({"dataset": src.dataset, "config": "default", "split": src.split,
                                    "offset": off, "length": page})
        for attempt in range(retries):
            try:
                with urllib.request.urlopen(f"{API}?{q}", timeout=60) as r:
                    data = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if attempt == retries - 1:
                    raise
                wait = float(e.headers.get("Retry-After") or 0) if e.code == 429 else 0
                time.sleep(max(wait, 5 * 2 ** attempt if e.code == 429 else 2 ** attempt))
            except OSError:  # network flakiness: back off and retry
                if attempt == retries - 1:
                    raise
                time.sleep(2 ** attempt)
        time.sleep(1.0)  # be polite to the public API
        batch = [x["row"] for x in data.get("rows", [])]
        rows += batch
        if len(batch) < page:
            break
    with open(out, "w", encoding="utf-8") as f:
        for r in rows[: src.limit]:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return out


def fetch_all(raw_dir: Path) -> dict[str, Path]:
    out = {}
    for s in SOURCES:
        stride = None
        if s.dataset.startswith("databricks/"):
            stride = 300
        if s.dataset.startswith("microsoft/llmail"):
            total = 370724 if s.split == "Phase1" else 90916
            stride = (total // (s.limit // 100)) // 100 * 100  # spread pages over the whole split
        out[s.name] = fetch(s, raw_dir, stride=stride)
        print(f"  {s.name}: {sum(1 for _ in open(out[s.name]))} rows ({s.licence}, {s.use})")
    return out
