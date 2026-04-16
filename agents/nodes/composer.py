import json
from collections import Counter
from datetime import datetime, timezone

import structlog

from agents.state import AgentState
from core.config import get_llm, get_settings
from core.schemas import TrendReport

logger = structlog.get_logger()


_GRANULARITY_VI = {"daily": "ngày", "weekly": "tuần", "monthly": "tháng"}

_TOPIC_NAME_VI: dict[str, str] = {
    "LLM Reasoning": "Suy luận LLM",
    "Vision-Language Models": "Mô hình Thị giác–Ngôn ngữ",
    "Reinforcement Learning": "Học tăng cường",
    "Efficient Models": "Mô hình Hiệu quả",
    "Code Generation": "Sinh mã",
    "Agents & Tool Use": "Agent & Sử dụng công cụ",
    "Diffusion & Generation": "Diffusion & Sinh nội dung",
    "RAG & Knowledge": "RAG & Tri thức",
    "Safety & Alignment": "An toàn & Alignment",
    "Mixture of Experts": "Mixture of Experts",
    "3D & Robotics": "3D & Robot",
    "Audio & Speech": "Âm thanh & Giọng nói",
    "Long Context": "Ngữ cảnh dài",
    "Medical & Science": "Y tế & Khoa học",
    "Scaling & Architecture": "Scaling & Kiến trúc",
    "Video Understanding": "Hiểu video",
    "Benchmarks & Evaluation": "Benchmark & Đánh giá",
    "Other": "Khác",
}


def _vi_topic(topic: str) -> str:
    return _TOPIC_NAME_VI.get(topic, topic)


def _build_no_llm_composed(top_papers, state) -> dict:
    """Build composed dict from keyword-scored papers without LLM, summary in Vietnamese."""
    topic_counter: Counter = Counter()
    keyword_counter: Counter = Counter()
    for p in top_papers:
        topic_counter.update(p.topics)
        keyword_counter.update(p.keywords)

    top_topics = [t for t, _ in topic_counter.most_common(5)]
    trending_keywords = [k for k, _ in keyword_counter.most_common(8)]

    gran_vi = _GRANULARITY_VI.get(state.granularity, state.granularity)
    topics_str = ", ".join(top_topics) if top_topics else "Chưa xác định"
    keywords_str = ", ".join(trending_keywords) if trending_keywords else "Chưa có"

    lines = [
        f"📊 Phân tích xu hướng {gran_vi} {state.date_ref} — {len(top_papers)} bài báo.",
        f"🔥 Chủ đề nổi bật: {topics_str}.",
        f"🏷️ Từ khoá kỹ thuật: {keywords_str}.",
    ]
    if top_papers:
        top3_titles = "; ".join(f'"{p.title[:70]}"' for p in top_papers[:3])
        lines.append(f"📄 Bài được upvote nhiều nhất: {top3_titles}.")

    return {
        "summary": "\n".join(lines),
        "top_topics": top_topics,
        "trending_keywords": trending_keywords,
        "citations": [p.paper_id for p in top_papers[:10]],
    }


async def run(state: AgentState) -> AgentState:
    """
    Build the final TrendReport from scored_papers and critic-approved citations.
    In no_llm_mode: aggregate topics/keywords by frequency without LLM.
    """
    settings = get_settings()

    # Sort by upvote_score, include all scored papers (no cap — composer uses no LLM)
    top_papers = sorted(
        state.scored_papers, key=lambda p: p.upvote_score, reverse=True
    )

    # Build rough topic_mapping from fine topics
    topic_mapping: dict[str, list[str]] = {}
    for paper in top_papers:
        for topic in paper.topics:
            topic_mapping.setdefault(topic, []).append(paper.paper_id)

    # Composer always uses deterministic aggregation — LLM expert insights
    # come from the analyzer node, no need for a second LLM call here.
    composed = _build_no_llm_composed(top_papers, state)
    logger.info("composer.done_stat", papers=len(top_papers), trace_id=state.trace_id)

    is_partial = state.step_count >= settings.max_agent_steps or not state.scored_papers

    # Enrich summary with analyzer signals if available
    summary = composed.get("summary", "")
    insights = state.insights or {}
    signals = insights.get("signals", [])
    if signals:
        summary += "\n\n💡 **Nhận định:**\n" + "\n".join(f"- {s}" for s in signals)

    report = TrendReport(
        query=state.query,
        granularity=state.granularity,
        date_ref=state.date_ref,
        papers=top_papers,
        top_topics=composed.get("top_topics", []),
        trending_keywords=composed.get("trending_keywords", []),
        topic_mapping=topic_mapping,
        summary=summary,
        citations=state.citations or composed.get("citations", []),
        insights=insights,
        validation_score=state.validation_score,
        validation_passed=state.validation_passed,
        validation_notes=state.validation_notes,
        generated_at=datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
        agent_steps_used=state.step_count + 1,
        is_partial=is_partial,
    )

    logger.info(
        "composer.done",
        top_topics=report.top_topics[:5],
        is_partial=is_partial,
        trace_id=state.trace_id,
    )

    return state.model_copy(
        update={
            "draft_report": composed.get("summary", ""),
            "final_report": report,
            "is_complete": True,
            "step_count": state.step_count + 1,
        }
    )
