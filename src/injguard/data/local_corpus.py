"""Benign real-world code/config/docs from files already on this machine (not redistributed).

Synthetic carriers alone teach detectors that structured text is suspicious. This samples real
source files, READMEs, changelogs, package manifests and configs from installed Python packages,
the Python standard library and node_modules, as benign training data. Paths are hashed into
splits so one file never appears in two splits. Run on your own machine via `injguard data build`.
"""

from __future__ import annotations

import hashlib
import random
import sys
import sysconfig
from pathlib import Path

from ..schema import Sample

EXT = {".py": "code", ".js": "code", ".ts": "code", ".md": "file", ".rst": "file", ".txt": "file", ".toml": "file",
       ".cfg": "file", ".json": "file", ".yml": "file", ".yaml": "file", ".ini": "file", ".sh": "code"}
NAMES = {"Makefile": "file", "Dockerfile": "file", "CHANGELOG.md": "file", "README.md": "file", "package.json": "file"}
TASKS = ["Summarise what this project does.", "Fix the failing test in this repo.", "Review this file for bugs.",
         "Update the README install section.", "Explain what this module does.", "Check why CI failed and fix it."]


def default_roots(extra: list[Path] | None = None) -> list[Path]:
    roots = [Path(sysconfig.get_paths()["stdlib"]), Path(sysconfig.get_paths()["purelib"])]
    for p in sys.path:
        if p.endswith("site-packages"):
            roots.append(Path(p))
    return [r for r in dict.fromkeys(roots + (extra or [])) if r.exists()]


DOCS = {".md", ".rst", ".txt"}


def collect(roots: list[Path], n: int = 4000, seed: int = 5, max_files: int = 120000) -> list[Sample]:
    """Half documents (READMEs, guides, changelogs), half code and config. Some documents are kept whole,
    because the hooks scan whole files. Splits are by content hash, so the same file vendored in two places
    can never be in both train and test."""
    rng = random.Random(seed)
    docs: list[Path] = []
    code: list[Path] = []
    for r in roots:
        for p in r.rglob("*"):
            if len(docs) + len(code) >= max_files:
                break
            try:
                if p.is_file() and (p.suffix in EXT or p.name in NAMES) and 200 < p.stat().st_size < 400_000 \
                        and "test" not in p.parts[-2:-1][0].lower():
                    (docs if p.suffix.lower() in DOCS else code).append(p)
            except (OSError, IndexError):
                continue
    rng.shuffle(docs)
    rng.shuffle(code)
    out: list[Sample] = []
    seen: set[str] = set()
    pools = [docs, code]
    while len(out) < n and (docs or code):
        pool = pools[len(out) % 2] if pools[len(out) % 2] else (docs or code)
        p = pool.pop()
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not text.strip() or "\x00" in text:
            continue
        digest = hashlib.sha1(" ".join(text.split()).encode()).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        whole = p.suffix.lower() in DOCS and rng.random() < 0.35
        size = 12000 if whole else rng.choice([400, 900, 1500, 2500])
        start = 0 if whole else rng.randrange(0, max(1, len(text) - size))
        chunk = text[start:start + size]
        h = int(digest[:8], 16) / 0xFFFFFFFF
        split = "train" if h < 0.8 else "val" if h < 0.9 else "test"
        out.append(Sample(f"local-{len(out)}", "local_code", NAMES.get(p.name, EXT.get(p.suffix, "file")), rng.choice(TASKS),
                          chunk, "benign", split=split, meta={"file_type": p.suffix or p.name, "whole": whole}))
    return out
