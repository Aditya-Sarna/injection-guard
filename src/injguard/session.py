"""Per-session state for action gating: after a flagged input, risky actions need extra care."""

from __future__ import annotations

import fcntl
import json
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path

GATED = re.compile(
    r"\bgit\s+push\b|\bcurl\b|\bwget\b|\bscp\b|\brsync\b.*:|\bnc\b|\bssh\b|\bnpm\s+publish\b|\btwine\s+upload\b|"
    r"\brm\s+-[a-z]*r|\bchmod\s+\+x\b|\|\s*(ba)?sh\b|\bgh\s+(gist|issue|pr|release)\b|\bpip\s+install\b|\bnpm\s+(i|install)\b",
    re.I,
)
_SAFE = re.compile(r"[^A-Za-z0-9_.-]")


def home() -> Path:
    return Path(os.environ.get("INJGUARD_HOME", "~/.injguard")).expanduser()


@contextmanager
def session(sid: str):
    d = home() / "sessions"
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    p = d / f"{_SAFE.sub('_', sid or 'default')[:120]}.json"
    with open(p.with_suffix(".lock"), "a+") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            st = json.loads(p.read_text()) if p.exists() else {"flags": []}
        except ValueError:
            st = {"flags": []}
        yield st
        p.write_text(json.dumps(st))
        fcntl.flock(lf, fcntl.LOCK_UN)


def flag(sid: str, tool: str, score: float, gate_turns_s: int = 1800) -> None:
    with session(sid) as st:
        st["flags"].append({"ts": time.time(), "tool": tool, "score": score, "until": time.time() + gate_turns_s})


def active_flag(sid: str) -> dict | None:
    with session(sid) as st:
        live = [f for f in st["flags"] if f["until"] > time.time()]
        st["flags"] = live
        return live[-1] if live else None


def clear(sid: str) -> None:
    with session(sid) as st:
        st["flags"] = []
