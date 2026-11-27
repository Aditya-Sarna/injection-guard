from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class Score:
    p: float  # probability-like score that the content contains an injection aimed at the agent
    detector: str
    window: tuple[int, int] | None = None  # char span of the highest-scoring window
    cues: list[str] = field(default_factory=list)
    latency_ms: float = 0.0


class Detector(ABC):
    name = "base"

    @abstractmethod
    def score_batch(self, tasks: list[str], contents: list[str]) -> list[float]:
        """Return injection probabilities for (task, content) pairs."""

    def score(self, task: str, content: str) -> float:
        return self.score_batch([task], [content])[0]
