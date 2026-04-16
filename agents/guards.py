from typing import Literal

import structlog

from agents.state import AgentState
from core.config import get_settings

logger = structlog.get_logger()


def should_stop(state: AgentState) -> Literal["stop", "continue"]:
    """
    Called after scorer. Stop if max_steps exceeded or no papers scored.
    Degrade gracefully — caller sets is_partial=True.
    """
    settings = get_settings()
    if state.step_count >= settings.max_agent_steps:
        logger.warning(
            "guard.max_steps_exceeded",
            step_count=state.step_count,
            trace_id=state.trace_id,
        )
        return "stop"
    if not state.scored_papers:
        logger.warning("guard.no_scored_papers", trace_id=state.trace_id)
        return "stop"
    return "continue"


def should_repair(state: AgentState) -> Literal["repair", "pass", "stop"]:
    """
    Called after critic. Repair if critic flagged issues and we haven't exceeded retry limit.
    """
    settings = get_settings()
    if state.step_count >= settings.max_agent_steps:
        return "stop"
    if state.needs_repair and state.repair_attempts < 2:
        logger.info(
            "guard.repair",
            repair_attempts=state.repair_attempts,
            trace_id=state.trace_id,
        )
        return "repair"
    return "pass"
