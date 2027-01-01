"""Statistics and scoring. Pure functions, unit-tested."""
from __future__ import annotations

import math


def percentile(sorted_values: list[float], p: float) -> float:
    """Linear-interpolated percentile of an ascending list; p in [0, 100]."""
    if not sorted_values:
        return math.nan
    if len(sorted_values) == 1:
        return sorted_values[0]
    k = (len(sorted_values) - 1) * p / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (k - lo)


def compute_stats(values: list[float], trim_percent: float = 0.0) -> dict[str, float]:
    """Median, mean, p95, p99, min, max, optionally after trimming the slowest trim_percent."""
    ordered = sorted(values)
    if trim_percent > 0 and len(ordered) > 4:
        keep = max(1, int(round(len(ordered) * (1 - trim_percent / 100.0))))
        ordered = ordered[:keep]
    if not ordered:
        return {"n": 0}
    return {
        "n": len(ordered),
        "min": ordered[0],
        "median": percentile(ordered, 50),
        "mean": sum(ordered) / len(ordered),
        "p95": percentile(ordered, 95),
        "p99": percentile(ordered, 99),
        "max": ordered[-1],
    }


def metric_score(value_ms: float, best_ms: float = 500.0, worst_ms: float = 10000.0) -> float:
    """Map a latency to 0..100 on a log scale: best_ms or faster scores 100, worst_ms or slower 0."""
    if value_ms <= best_ms:
        return 100.0
    if value_ms >= worst_ms:
        return 0.0
    return 100.0 * (math.log(worst_ms) - math.log(value_ms)) / (math.log(worst_ms) - math.log(best_ms))


def composite_score(stats: dict[str, float], success_rate: float, weights: tuple[float, float, float] = (0.6, 0.3, 0.1)) -> float:
    """Example composite: weighted median/p95/p99 latency scores, scaled by success rate. Weights are configurable."""
    if not stats or stats.get("n", 0) == 0:
        return 0.0
    w_med, w_p95, w_p99 = weights
    latency = w_med * metric_score(stats["median"]) + w_p95 * metric_score(stats["p95"]) + w_p99 * metric_score(stats["p99"])
    return round(latency * success_rate, 2)
