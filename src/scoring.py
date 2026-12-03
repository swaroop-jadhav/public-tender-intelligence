"""Simple, explainable opportunity scoring.

Every criterion is turned into a percentile rank (0 = worst, 1 = best among the
compared items), then combined with weights. Percentile ranks keep the score
readable and stop one extreme value from dominating.
"""
import numpy as np
import pandas as pd


def weighted_score(metrics: pd.DataFrame, weights: dict, lower_is_better=()) -> pd.Series:
    ranks = pd.DataFrame(index=metrics.index)
    for col in weights:
        ranks[col] = metrics[col].rank(pct=True, ascending=col not in lower_is_better)
    # An item without data for a criterion gets the middle rank instead of being dropped
    ranks = ranks.fillna(0.5)
    total = sum(weights.values())
    return sum(ranks[c] * w for c, w in weights.items()) / total


def score_parts(metrics: pd.DataFrame, weights: dict, lower_is_better=()) -> pd.DataFrame:
    """Contribution of each criterion to the score (they add up to the score)."""
    total = sum(weights.values())
    parts = pd.DataFrame(index=metrics.index)
    for col, w in weights.items():
        rank = metrics[col].rank(pct=True, ascending=col not in lower_is_better).fillna(0.5)
        parts[col] = rank * w / total
    return parts


def weight_sensitivity(metrics, weights, lower_is_better=(), runs=2000, top_n=3, seed=42):
    """Re-score with random weights and count how often each item ends in the top n."""
    rng = np.random.default_rng(seed)
    cols = list(weights)
    top_counts = pd.Series(0, index=metrics.index, dtype=float)
    ranks = []
    for w in rng.dirichlet(np.ones(len(cols)), size=runs):
        score = weighted_score(metrics, dict(zip(cols, w)), lower_is_better)
        position = score.rank(ascending=False)
        top_counts += position <= top_n
        ranks.append(position)
    ranks = pd.concat(ranks, axis=1)
    return pd.DataFrame({
        f"in_top{top_n}_pct": 100 * top_counts / runs,
        "median_rank": ranks.median(axis=1),
        "best_rank": ranks.min(axis=1),
        "worst_rank": ranks.max(axis=1),
    })
