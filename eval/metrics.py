"""
Evaluation metrics for the HF Paper Trend Analyst system.
All metrics are derived from Paper Espresso (Du et al., 2026) baseline observations.
"""

from datetime import date


def timeliness_score(predicted_date: date, actual_peak_date: date) -> int:
    """
    Number of days the system detected the trend BEFORE the topic peaked.
    Paper Espresso: topics take 8 months to peak → wide early-detection window.
    Positive = early detection. Negative = late detection.
    """
    return (actual_peak_date - predicted_date).days


def novelty_rank_correlation(
    predicted_novelty: list[float],
    actual_upvotes: list[int],
) -> float:
    """
    Spearman ρ between novelty score and actual upvotes.
    Paper Espresso baseline: ρ = 0.185 (p < 10^-98, n=13,013).
    Target: ρ > 0.15 on our eval set.
    """
    from scipy.stats import spearmanr

    rho, _ = spearmanr(predicted_novelty, actual_upvotes)
    return float(rho)


def lifecycle_accuracy(predicted: str, actual: str) -> float:
    return 1.0 if predicted == actual else 0.0


def recall_at_k(predicted_topics: list[str], expected_topics: list[str], k: int = 5) -> float:
    """Recall of expected topics in top-k predicted topics."""
    if not expected_topics:
        return 1.0
    predicted_set = set(t.lower() for t in predicted_topics[:k])
    expected_set = set(t.lower() for t in expected_topics)
    return len(predicted_set & expected_set) / len(expected_set)


def citation_accuracy(report_citations: list[str], valid_paper_ids: set[str]) -> float:
    """Fraction of cited papers that actually exist in the source corpus."""
    if not report_citations:
        return 0.0
    valid = sum(1 for c in report_citations if c in valid_paper_ids)
    return valid / len(report_citations)
