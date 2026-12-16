from __future__ import annotations


def mutation_score(killed: int, denominator: int) -> float:
    return (killed / denominator * 100.0) if denominator else 0.0


def delta(current: float, initial: float) -> float:
    return current - initial
