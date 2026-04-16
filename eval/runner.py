"""
Evaluation runner — runs the agent against golden_set cases and reports metrics.
Does NOT import agents directly — calls via HTTP to avoid circular imports per CLAUDE.md.
"""

import json
import time
from pathlib import Path

import httpx
import structlog

from eval.metrics import (
    citation_accuracy,
    lifecycle_accuracy,
    novelty_rank_correlation,
    recall_at_k,
    timeliness_score,
)

logger = structlog.get_logger()

THRESHOLDS = {
    "recall_at_5": 0.70,
    "citation_accuracy": 0.90,
    "lifecycle_accuracy": 0.75,   # 5-class problem
    "novelty_rank_correlation": 0.15,   # Paper Espresso baseline = 0.185
    "topic_consolidation_f1": 0.70,
    "p95_latency_ms": 10000,
}

GOLDEN_PATH = Path(__file__).parent / "golden_set" / "golden_v1.json"
API_BASE = "http://localhost:8000"


async def run_eval(user_id: str = "eval_runner") -> dict:
    golden_cases = json.loads(GOLDEN_PATH.read_text())
    results = []

    async with httpx.AsyncClient(base_url=API_BASE, timeout=120) as client:
        for case in golden_cases:
            start_ms = time.time() * 1000
            resp = await client.post(
                "/analyze",
                json={
                    "query": f"Top trending topics for {case['date_ref']}",
                    "user_id": user_id,
                    "granularity": case["granularity"],
                    "date_ref": case["date_ref"],
                },
            )
            latency_ms = time.time() * 1000 - start_ms

            if resp.status_code != 200:
                results.append({"id": case["id"], "error": resp.text, "latency_ms": latency_ms})
                continue

            report = resp.json()

            r_at_5 = recall_at_k(
                report.get("top_topics", []),
                case["expected_top_topics"],
                k=5,
            )
            cite_acc = citation_accuracy(
                report.get("citations", []),
                {p["paper_id"] for p in report.get("papers", [])},
            )
            lc_scores = [
                lifecycle_accuracy(
                    next(
                        (p["lifecycle_phase"] for p in report.get("papers", []) if topic.lower() in [t.lower() for t in p.get("topics", [])]),
                        "unknown",
                    ),
                    phase,
                )
                for topic, phase in case["expected_lifecycle"].items()
            ]
            lc_acc = sum(lc_scores) / len(lc_scores) if lc_scores else 0.0

            results.append(
                {
                    "id": case["id"],
                    "recall_at_5": r_at_5,
                    "citation_accuracy": cite_acc,
                    "lifecycle_accuracy": lc_acc,
                    "latency_ms": latency_ms,
                    "is_partial": report.get("is_partial", False),
                }
            )
            logger.info("eval.case_done", **results[-1])

    # Aggregate
    numeric_keys = ["recall_at_5", "citation_accuracy", "lifecycle_accuracy", "latency_ms"]
    aggregated = {}
    for k in numeric_keys:
        vals = [r[k] for r in results if k in r]
        aggregated[k] = sum(vals) / len(vals) if vals else 0.0

    passed = all(
        aggregated.get(k, 0) >= v
        for k, v in THRESHOLDS.items()
        if k in aggregated
    )

    summary = {
        "passed": passed,
        "thresholds": THRESHOLDS,
        "aggregated": aggregated,
        "cases": results,
    }
    logger.info("eval.summary", passed=passed, **aggregated)
    return summary


if __name__ == "__main__":
    import asyncio

    result = asyncio.run(run_eval())
    print(json.dumps(result, indent=2))
