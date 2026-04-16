"""
Monthly job node — consolidates fine-grained topics into ~20 coarse clusters.
NOT called in real-time agent graph. Runs via app.cli consolidate.
"""

import structlog
from langchain.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from core.config import get_llm, get_settings

from core.config import get_settings

logger = structlog.get_logger()


async def consolidate_monthly_topics(
    fine_topics: list[tuple[str, int]],  # (label, count)
    settings=None,
) -> dict:
    """
    LangChain pipeline to consolidate fine → ~20 coarse clusters.
    Paper Espresso: ~50:1 compression, target 15-20 clusters.
    Only runs in monthly scheduled job — not in real-time graph.
    """
    if settings is None:
        settings = get_settings()

    prompt = PromptTemplate.from_file("core/prompts/topic_consolidation_v1.txt")
    chain = prompt | get_llm(settings) | JsonOutputParser()

    capped = fine_topics[:200]  # cap to avoid context overflow
    result = await chain.ainvoke({"topics_with_counts": capped})

    logger.info(
        "consolidator.done",
        input_topics=len(capped),
        output_clusters=len(result.get("consolidated_topics", [])),
    )
    return result
