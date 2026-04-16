"""
Paper Espresso (Du et al., arXiv:2604.04562, 2026) scoring logic.
All functions are pure — no DB access, no LLM calls.
"""

import math
from typing import Optional


def upvote_score(upvotes: int) -> float:
    """
    log1p scale to handle right-skewed distribution.
    Paper Espresso: skewness=5.28, median=13, P90=52.
    Do NOT normalize to [0,1] — relative ranking is sufficient.
    """
    return math.log1p(upvotes)


def compute_novelty(
    paper_topics: list[str],
    cooccurrence_matrix: dict[tuple[str, str], int],
    topic_counts: dict[str, int],
    total_papers: int,
    alpha: float = 0.5,  # Laplace smoothing as in Paper Espresso
) -> float:
    """
    Novelty = negated mean PMI across all topic pairs.
    High novelty → unusual topic combination → likely 2× upvotes (Paper Espresso Section 4.4).

    PMI(t_i, t_j) = log2( P(t_i, t_j) / (P(t_i) * P(t_j)) )
    novelty(paper) = -mean( PMI(t_i, t_j) for all topic pairs )
    """
    if len(paper_topics) < 2:
        return 0.0

    pmi_values = []
    for i, t_i in enumerate(paper_topics):
        for t_j in paper_topics[i + 1 :]:
            pair = tuple(sorted([t_i, t_j]))
            p_ij = (cooccurrence_matrix.get(pair, 0) + alpha) / (total_papers + alpha)
            p_i = (topic_counts.get(t_i, 0) + alpha) / (total_papers + alpha)
            p_j = (topic_counts.get(t_j, 0) + alpha) / (total_papers + alpha)
            pmi = math.log2(p_ij / (p_i * p_j))
            pmi_values.append(pmi)

    return -sum(pmi_values) / len(pmi_values) if pmi_values else 0.0


def classify_lifecycle(
    peak_proportion: float,
    current_proportion: float,    # avg last 3 months
    months_since_peak: int,
    ols_slope_6m: float,           # β
    recent_fraction: float,        # ρ
    total_papers: int,
    months_active: int,
) -> str:
    """
    Implement the exact 5-phase Gartner Hype Cycle from Paper Espresso Section 4.3.
    Uses pure statistics — NO LLM calls.

    δ = p_cur / p_peak (decline ratio)
    β = OLS slope over last 6 months
    ρ = fraction of papers in last 8 months / total
    """
    delta = current_proportion / peak_proportion if peak_proportion > 0 else 0.0

    if months_active <= 8 or (recent_fraction > 0.60 and total_papers < 200):
        return "innovation_trigger"

    if (delta > 0.70 and months_since_peak <= 6) or (ols_slope_6m > 0.001 and delta > 0.65):
        return "peak_of_inflated_expectations"

    if (delta < 0.65 and ols_slope_6m <= 0.0003) or (ols_slope_6m < -0.001 and delta < 0.75):
        return "trough_of_disillusionment"

    if delta < 0.65 and ols_slope_6m > 0.0003:
        return "slope_of_enlightenment"

    return "plateau_of_productivity"


def classify_github_lifecycle(
    age_days: int,
    star_velocity: float,       # stars/day
    total_stars: int,
    forks: int,
    median_velocity: float = 5.0,  # median velocity across all repos in batch
) -> str:
    """
    GitHub-specific lifecycle classification based on repo age + star velocity.
    Adapted from Gartner Hype Cycle logic but using repo signals instead of paper counts.

    Signals:
    - age_days: repo age
    - star_velocity: stars/day (momentum indicator)
    - total_stars: absolute popularity
    - forks: indicates active usage/contribution (not just watching)
    """
    fork_ratio = forks / max(total_stars, 1)

    # Very new repos gaining traction fast
    if age_days <= 14 and star_velocity > 0:
        return "innovation_trigger"

    # Active hype: growing fast relative to peers
    if star_velocity >= median_velocity * 1.5 and age_days <= 90:
        return "peak_of_inflated_expectations"

    # Older repo, high absolute stars but velocity slowing
    if age_days > 90 and star_velocity < 1.0 and total_stars > 500:
        if fork_ratio > 0.15:
            return "slope_of_enlightenment"   # still being used/contributed
        return "trough_of_disillusionment"

    # Growing steadily but not explosively
    if 0.5 <= star_velocity < median_velocity * 1.5:
        return "slope_of_enlightenment"

    # Established, stable
    if age_days > 180 and total_stars > 1000:
        return "plateau_of_productivity"

    return "innovation_trigger"  # default for new repos without enough signal


def compute_jaccard_matrix(
    topic_papers: dict[str, set[str]],  # topic → set of paper_ids
) -> dict[tuple[str, str], float]:
    """
    Jaccard = |A ∩ B| / |A ∪ B|.
    Normalizes raw co-occurrence to reveal genuine coupling (Paper Espresso Section 4.2).
    """
    topics = list(topic_papers.keys())
    result: dict[tuple[str, str], float] = {}
    for i, t_i in enumerate(topics):
        for t_j in topics[i + 1 :]:
            intersection = len(topic_papers[t_i] & topic_papers[t_j])
            union = len(topic_papers[t_i] | topic_papers[t_j])
            # Sort keys alphabetically — consistent with TopicCooccurrence DB model
            key = tuple(sorted([t_i, t_j]))
            result[key] = intersection / union if union > 0 else 0.0
    return result
