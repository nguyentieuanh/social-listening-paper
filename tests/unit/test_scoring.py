import math

import pytest

from core.scoring import (
    classify_lifecycle,
    compute_jaccard_matrix,
    compute_novelty,
    upvote_score,
)


class TestUpvoteScore:
    def test_zero_upvotes(self):
        assert upvote_score(0) == pytest.approx(math.log1p(0))

    def test_positive_upvotes(self):
        assert upvote_score(13) == pytest.approx(math.log1p(13))

    def test_monotone_increasing(self):
        assert upvote_score(52) > upvote_score(13) > upvote_score(1)


class TestComputeNovelty:
    def test_single_topic_returns_zero(self):
        assert compute_novelty(["RL"], {}, {}, 100) == 0.0

    def test_expected_pair_has_lower_novelty_than_avoidant_pair(self):
        # Topics that appear together MORE than chance → positive PMI → negative novelty
        cooc_expected = {("deep learning", "nlp"): 30}
        counts_expected = {"deep learning": 40, "nlp": 35}
        novelty_expected = compute_novelty(
            ["deep learning", "nlp"], cooc_expected, counts_expected, 100
        )

        # Topics that almost NEVER co-occur despite both being common → negative PMI → positive novelty
        cooc_avoidant = {("deep learning", "nlp"): 0}
        counts_avoidant = {"deep learning": 80, "nlp": 70}
        novelty_avoidant = compute_novelty(
            ["deep learning", "nlp"], cooc_avoidant, counts_avoidant, 100
        )

        # Avoidant pair = unusual combination → higher novelty score
        assert novelty_avoidant > novelty_expected

    def test_laplace_smoothing_prevents_log_zero(self):
        # pair not in matrix — should not raise
        result = compute_novelty(["topic_a", "topic_b"], {}, {}, 100, alpha=0.5)
        assert isinstance(result, float)


class TestClassifyLifecycle:
    def test_innovation_trigger_young_topic(self):
        phase = classify_lifecycle(
            peak_proportion=0.1,
            current_proportion=0.1,
            months_since_peak=2,
            ols_slope_6m=0.002,
            recent_fraction=0.9,
            total_papers=50,
            months_active=3,
        )
        assert phase == "innovation_trigger"

    def test_peak_of_inflated_expectations(self):
        phase = classify_lifecycle(
            peak_proportion=1.0,
            current_proportion=0.85,
            months_since_peak=3,
            ols_slope_6m=0.002,
            recent_fraction=0.5,
            total_papers=500,
            months_active=12,
        )
        assert phase == "peak_of_inflated_expectations"

    def test_trough_of_disillusionment(self):
        phase = classify_lifecycle(
            peak_proportion=1.0,
            current_proportion=0.5,
            months_since_peak=10,
            ols_slope_6m=-0.002,
            recent_fraction=0.3,
            total_papers=500,
            months_active=24,
        )
        assert phase == "trough_of_disillusionment"

    def test_slope_of_enlightenment(self):
        phase = classify_lifecycle(
            peak_proportion=1.0,
            current_proportion=0.6,
            months_since_peak=15,
            ols_slope_6m=0.001,
            recent_fraction=0.3,
            total_papers=300,
            months_active=30,
        )
        assert phase == "slope_of_enlightenment"


class TestComputeJaccardMatrix:
    def test_empty_topics(self):
        assert compute_jaccard_matrix({}) == {}

    def test_disjoint_topics(self):
        matrix = compute_jaccard_matrix(
            {"rl": {"p1", "p2"}, "cv": {"p3", "p4"}}
        )
        assert matrix[("cv", "rl")] == pytest.approx(0.0)

    def test_identical_topics(self):
        matrix = compute_jaccard_matrix(
            {"rl": {"p1", "p2"}, "nlp": {"p1", "p2"}}
        )
        assert matrix[("nlp", "rl")] == pytest.approx(1.0)

    def test_partial_overlap(self):
        matrix = compute_jaccard_matrix(
            {"a": {"p1", "p2", "p3"}, "b": {"p2", "p3", "p4"}}
        )
        # intersection=2, union=4 → 0.5
        assert matrix[("a", "b")] == pytest.approx(0.5)
