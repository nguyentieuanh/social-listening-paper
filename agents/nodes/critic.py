import structlog

from agents.state import AgentState
from core.config import get_llm, get_settings

logger = structlog.get_logger()


async def run(state: AgentState) -> AgentState:
    """
    Verify that draft_report citations are grounded in scored_papers.
    Sets needs_repair=True if critic finds issues.
    In no_llm_mode: pass through with all citations approved.
    """
    if not state.draft_report:
        # Nothing to critique yet — pass through
        return state.model_copy(update={"step_count": state.step_count + 1})

    settings = get_settings()

    if settings.no_llm_mode:
        # No LLM — approve all papers as valid citations
        valid_citations = [p.paper_id for p in state.scored_papers[:30]]
        logger.info("critic.no_llm_passthrough", citations=len(valid_citations), trace_id=state.trace_id)
        return state.model_copy(
            update={
                "citations": valid_citations,
                "needs_repair": False,
                "step_count": state.step_count + 1,
            }
        )

    from langchain.prompts import PromptTemplate
    from langchain_core.output_parsers import JsonOutputParser

    prompt = PromptTemplate.from_file("core/prompts/critic_v1.txt")
    llm = get_llm(settings)
    chain = prompt | llm | JsonOutputParser()

    source_papers = [
        {"paper_id": p.paper_id, "title": p.title[:120]} for p in state.scored_papers[:30]
    ]

    try:
        verdict = await chain.ainvoke(
            {
                "draft_report": state.draft_report[:3000],
                "source_papers": source_papers,
            }
        )
    except Exception as exc:
        logger.error("critic.failed", error=str(exc), trace_id=state.trace_id)
        return state.model_copy(
            update={
                "errors": state.errors + [f"critic failed: {exc}"],
                "step_count": state.step_count + 1,
            }
        )

    passed = verdict.get("verdict") == "pass"
    valid_citations = verdict.get("valid_citation_ids", [])
    issues = verdict.get("issues", [])

    logger.info(
        "critic.verdict",
        passed=passed,
        issues=len(issues),
        trace_id=state.trace_id,
    )

    return state.model_copy(
        update={
            "citations": valid_citations,
            "needs_repair": not passed,
            "repair_attempts": state.repair_attempts + (0 if passed else 1),
            "errors": state.errors + issues if not passed else state.errors,
            "step_count": state.step_count + 1,
        }
    )
