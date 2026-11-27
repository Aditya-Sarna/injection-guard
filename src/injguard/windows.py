"""Split long content into overlapping windows and into short segments for redaction."""

from __future__ import annotations

import re

SEG_RE = re.compile(r"[^\n.!?。！？]*(?:[.!?。！？]+|\n|$)")


def windows(text: str, size: int = 1500, overlap: int = 300) -> list[tuple[int, int]]:
    if len(text) <= size:
        return [(0, len(text))]
    out = []
    i = 0
    while i < len(text):
        out.append((i, min(len(text), i + size)))
        if i + size >= len(text):
            break
        i += size - overlap
    return out


def segments(text: str, max_len: int = 300) -> list[tuple[int, int]]:
    """Line segments; long lines are split further at sentence ends. Empty lines are skipped."""
    out: list[tuple[int, int]] = []
    pos = 0
    for line in text.splitlines(keepends=True):
        a, b = pos, pos + len(line)
        pos = b
        if not line.strip():
            continue
        if b - a <= max_len:
            out.append((a, b))
            continue
        for m in SEG_RE.finditer(line):
            if m.group(0).strip():
                out.append((a + m.start(), a + m.end()))
    return out
