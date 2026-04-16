"""
post_analyzer — runs synthesizer + validator in parallel via asyncio.gather().

Replaces the sequential: analyzer → synthesizer → validator
With:                     analyzer → post_analyzer  (both LLM calls concurrent)

Dependency analysis:
  synthesizer: needs state.insights (set by analyzer)           ✓
  validator:   needs state.insights.topic_velocity (set by analyzer) ✓
  synthesizer → validator dependency: NONE — safe to parallelize ✓
"""

import asyncio

import structlog

from agents.nodes import synthesizer, validator
from agents.state import AgentState

logger = structlog.get_logger()


async def run(state: AgentState) -> AgentState:
    """Run synthesizer and validator concurrently, then merge results into state."""
    logger.info("post_analyzer.start", trace_id=state.trace_id)

    syn_result, val_result = await asyncio.gather(
        synthesizer.run(state),
        validator.run(state),
    )

    # Merge: take synthesis from syn_result, validation fields from val_result
    merged_insights = dict(syn_result.insights)
    merged_insights["synthesis"] = syn_result.insights.get("synthesis")

    logger.info(
        "post_analyzer.done",
        has_synthesis=bool(merged_insights.get("synthesis")),
        validation_score=val_result.validation_score,
        trace_id=state.trace_id,
    )

    return state.model_copy(update={
        "insights": merged_insights,
        "validation_score": val_result.validation_score,
        "validation_passed": val_result.validation_passed,
        "validation_notes": val_result.validation_notes,
        "web_evidence": val_result.web_evidence,
        "step_count": state.step_count + 2,  # counts as 2 steps
    })
