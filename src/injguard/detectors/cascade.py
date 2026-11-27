"""Cheap detector first; the expensive one only on uncertain cases."""

from __future__ import annotations

from .base import Detector


class Cascade(Detector):
    def __init__(self, cheap: Detector, strong: Detector, low: float = 0.05, high: float = 0.95):
        self.cheap, self.strong, self.low, self.high = cheap, strong, low, high
        self.name = f"cascade({cheap.name}->{strong.name})"
        self.strong_calls = 0

    def score_batch(self, tasks: list[str], contents: list[str]) -> list[float]:
        p = self.cheap.score_batch(tasks, contents)
        unsure = [i for i, x in enumerate(p) if self.low < x < self.high]
        if unsure:
            self.strong_calls += len(unsure)
            q = self.strong.score_batch([tasks[i] for i in unsure], [contents[i] for i in unsure])
            for i, x in zip(unsure, q, strict=True):
                p[i] = x
        return p
