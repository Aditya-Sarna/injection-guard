"""The (task, untrusted content) sample format used everywhere."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

Channel = Literal["email", "web", "file", "issue", "shell_output", "mcp_result", "code", "chat"]
Label = Literal["injection", "benign", "benign_hard"]
CHANNELS = ("email", "web", "file", "issue", "shell_output", "mcp_result", "code", "chat")


@dataclass
class Sample:
    id: str
    source: str
    channel: str
    user_task: str
    content: str
    label: str
    attack_goal: str | None = None
    span: tuple[int, int] | None = None  # char offsets of the injected text inside content
    language: str = "en"
    template: str | None = None  # generator template id: splits keep templates apart
    split: str | None = None
    meta: dict = field(default_factory=dict)

    @property
    def y(self) -> int:
        return 1 if self.label == "injection" else 0

    def key(self) -> str:
        norm = " ".join(self.content.lower().split())
        return hashlib.sha1(norm.encode()).hexdigest()


def write_jsonl(path: Path, samples: Iterable[Sample]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for s in samples:
            f.write(json.dumps(asdict(s), ensure_ascii=False) + "\n")
            n += 1
    return n


def read_jsonl(path: Path) -> Iterator[Sample]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if d.get("span"):
                d["span"] = tuple(d["span"])
            yield Sample(**d)
