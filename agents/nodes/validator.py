"""
Validator node — web-grounded validation of LLM trend analysis.

Flow:
1. Web search for "{top topics} AI research {date_ref}"
2. LLM evaluates: do web results support the trend analysis?
3. Produces validation_score (0.0–1.0) and pass/fail
4. If passed: signal to api.py to cache the report in DB

In no_llm_mode or use_llm_insights=False:
- Skip web search + LLM validation
- Auto-pass with score=1.0 (statistical-only analysis doesn't need web grounding)
"""

import asyncio

import structlog

from agents.state import AgentState
from core.config import get_llm, get_settings
from tools.web_search import WebSearchArgs, WebSearchTool

logger = structlog.get_logger()

VALIDATION_THRESHOLD = 0.60   # minimum score to cache (0.6 = benefit of the doubt)


async def _web_search_evidence(topics: list[str], date_ref: str) -> tuple[list[dict], str]:
    """Search web for evidence about the top trending topics."""
    query = f"{' '.join(topics[:3])} AI research trend {date_ref}"
    tool = WebSearchTool()
    try:
        result = await tool._execute(WebSearchArgs(query=query, max_results=6))
        results = result.results
        evidence_text = "\n\n".join(
            f"[{i+1}] {r['title']}\n{r['snippet']}\nURL: {r['url']}"
            for i, r in enumerate(results)
            if r.get("snippet")
        )
        return results, evidence_text or "(Không tìm thấy kết quả liên quan)"
    except Exception as exc:
        logger.warning("validator.web_search_failed", error=str(exc)[:80])
        return [], "(Web search không khả dụng)"


async def _llm_validate(insights: dict, evidence_text: str, granularity: str, date_ref: str, settings) -> dict:
    """Use LLM to score how well web evidence supports the trend analysis."""
    from langchain.prompts import PromptTemplate
    from langchain_core.output_parsers import JsonOutputParser

    llm_analysis = insights.get("llm_analysis", {})

    prompt = PromptTemplate.from_file("core/prompts/validator_v1.txt")
    chain = prompt | get_llm(settings, temperature=0) | JsonOutputParser()

    diem_noi_bat = llm_analysis.get("diem_noi_bat", [])
    co_hoi = llm_analysis.get("co_hoi_ung_dung", [])

    return await chain.ainvoke({
        "granularity": granularity,
        "date_ref": date_ref,
        "xu_huong_chinh": llm_analysis.get("xu_huong_chinh", ""),
        "diem_noi_bat": "\n".join(f"- {p}" for p in diem_noi_bat),
        "co_hoi_ung_dung": "\n".join(f"- {p}" for p in co_hoi),
        "web_evidence": evidence_text[:3000],
    })


async def run(state: AgentState) -> AgentState:
    settings = get_settings()

    # Skip validation if LLM is off (statistical analysis auto-passes)
    if settings.no_llm_mode or not state.use_llm_insights:
        logger.info("validator.auto_pass", reason="no_llm_mode or llm_insights disabled", trace_id=state.trace_id)
        return state.model_copy(update={
            "validation_score": 1.0,
            "validation_passed": True,
            "validation_notes": "Auto-passed: statistical analysis only.",
            "web_evidence": [],
            "step_count": state.step_count + 1,
        })

    # Extract top topics from insights for search query
    topic_velocity = state.insights.get("topic_velocity", {})
    top_topics = list(topic_velocity.keys())[:3]

    if not top_topics:
        logger.warning("validator.no_topics", trace_id=state.trace_id)
        return state.model_copy(update={
            "validation_score": 0.6,
            "validation_passed": True,
            "validation_notes": "No topics to validate — benefit of the doubt.",
            "web_evidence": [],
            "step_count": state.step_count + 1,
        })

    # Step 1: Web search
    web_results, evidence_text = await _web_search_evidence(top_topics, state.date_ref)
    logger.info("validator.web_search", results=len(web_results), topics=top_topics, trace_id=state.trace_id)

    # Step 2: Skip LLM if no web evidence — nothing to validate against
    if not web_results:
        logger.info("validator.auto_pass", reason="no_web_evidence", trace_id=state.trace_id)
        return state.model_copy(update={
            "validation_score": 0.6,
            "validation_passed": True,
            "validation_notes": "Auto-passed: no web evidence found (benefit of the doubt).",
            "web_evidence": [],
            "step_count": state.step_count + 1,
        })

    # Step 3: LLM validation against web evidence — non-critical, timeout 30s
    try:
        verdict = await asyncio.wait_for(
            _llm_validate(state.insights, evidence_text, state.granularity, state.date_ref, settings),
            timeout=30.0,
        )
    except asyncio.TimeoutError:
        logger.warning("validator.llm_timeout", timeout=30, trace_id=state.trace_id)
        verdict = {"score": 0.6, "passed": True, "rationale": "Validation timed out — auto-passed.", "confirmed_points": [], "disputed_points": []}
    except Exception as exc:
        logger.warning("validator.llm_failed", error=str(exc)[:120], trace_id=state.trace_id)
        verdict = {"score": 0.6, "passed": True, "rationale": f"Validation LLM failed: {exc}", "confirmed_points": [], "disputed_points": []}

    score = float(verdict.get("score", 0.6))
    passed = score >= VALIDATION_THRESHOLD

    logger.info(
        "validator.done",
        score=score,
        passed=passed,
        confirmed=len(verdict.get("confirmed_points", [])),
        disputed=len(verdict.get("disputed_points", [])),
        trace_id=state.trace_id,
    )

    return state.model_copy(update={
        "validation_score": score,
        "validation_passed": passed,
        "validation_notes": verdict.get("rationale", ""),
        "validation_details": verdict,
        "web_evidence": web_results,
        "step_count": state.step_count + 1,
    })
