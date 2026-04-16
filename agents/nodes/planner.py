import json

import structlog

from agents.state import AgentState
from core.config import get_settings

logger = structlog.get_logger()


def _default_plan(state: AgentState) -> list[str]:
    """
    Deterministic plan: fetch HF papers + GitHub trending repos.
    Two parallel data sources → richer cross-signal analysis.
    LLM is used downstream in analyzer (expert insights), not here.
    """
    settings = get_settings()

    # HF API hard cap is 100 per request. For weekly/monthly the fetcher
    # paginates day-by-day internally (up to 350 / 600 papers) so the limit
    # here is only used for the daily single-call case.
    hf_limits  = {"daily": 50,  "weekly": 100, "monthly": 100}
    gh_limits  = {"daily": 30,  "weekly": 50,  "monthly": 100}
    gh_stars   = {"daily": 3,   "weekly": 10,  "monthly": 20}

    hf_step = {
        "action": "hf_paper_fetcher",
        "granularity": state.granularity,
        "date_ref": state.date_ref,
        "sort": "publishedAt",
        "limit": hf_limits[state.granularity],
    }
    steps = [json.dumps(hf_step)]

    # Add GitHub fetch if token is available (user token takes priority over settings)
    gh_token = state.github_token or settings.github_token
    if gh_token:
        gh_step = {
            "action": "github_trending_fetcher",
            "granularity": state.granularity,
            "date_ref": state.date_ref,
            "limit": gh_limits[state.granularity],
            "min_stars": gh_stars[state.granularity],
            "github_token": gh_token,
        }
        steps.append(json.dumps(gh_step))

    return steps


async def run(state: AgentState) -> AgentState:
    plan_strings = _default_plan(state)
    logger.info("planner.done", steps=len(plan_strings), trace_id=state.trace_id)
    return state.model_copy(update={"plan": plan_strings, "step_count": state.step_count + 1})
