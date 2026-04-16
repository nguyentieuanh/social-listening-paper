"""
Business rule constants — all from Paper Espresso empirical findings.
Change requires eval run proving the new threshold does not regress metrics.
"""

# Trend analysis windows by granularity (days)
TREND_WINDOWS: dict[str, int] = {"daily": 1, "weekly": 7, "monthly": 30}

# Lifecycle classification — minimum data requirements (Paper Espresso Section 4.3)
MIN_PAPERS_FOR_LIFECYCLE = 15
MIN_ACTIVE_MONTHS = 4

# Topic consolidation
MAX_FINE_TOPICS_BEFORE_CONSOLIDATION = 50
TARGET_COARSE_TOPICS = 20   # ~20 clusters like Paper Espresso

# Novelty (PMI-based)
NOVELTY_HIGH_THRESHOLD = 0.7     # top quartile
LAPLACE_ALPHA = 0.5

# Context budget
MAX_PAPERS_IN_CONTEXT = 30
MAX_ABSTRACT_CHARS = 800
