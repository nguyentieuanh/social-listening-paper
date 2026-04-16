"""
Synthesizer node — cross-source synthesis of HF Papers + GitHub Trending insights.

Runs AFTER analyzer, BEFORE validator.

Conditions to run:
- Both HF papers and GitHub repos must be present in insights
- LLM must be enabled (no_llm_mode=False AND use_llm_insights=True)

If conditions not met: passes through unchanged (no synthesis added).

Output: state.insights["synthesis"] dict with:
  - ket_luan_chung: overall narrative
  - lien_ket_manh: strong cross-source signals
  - phan_ky: divergences between research and practice
  - co_hoi_noi_bat: product/tool opportunities
  - du_bao: short-term predictions
"""

import json

import structlog

from agents.state import AgentState
from core.config import get_llm, get_settings

logger = structlog.get_logger()


def _fmt_list(items: list, max_items: int = 5) -> str:
    if not items:
        return "  (không có)"
    return "\n".join(f"  - {i}" for i in items[:max_items])


def _fmt_dict(d: dict, max_items: int = 8) -> str:
    if not d:
        return "{}"
    return json.dumps(dict(list(d.items())[:max_items]), ensure_ascii=False)


async def run(state: AgentState) -> AgentState:
    settings = get_settings()
    insights = dict(state.insights)

    gh = insights.get("github", {})
    hf_total = len([p for p in state.scored_papers if p.source != "github"])
    gh_total = gh.get("total", 0)

    # Skip if no GitHub data or LLM disabled
    if gh_total == 0:
        logger.info("synthesizer.skip", reason="no_github_data", trace_id=state.trace_id)
        return state.model_copy(update={"step_count": state.step_count + 1})

    if settings.no_llm_mode or not state.use_llm_insights:
        # Rule-based synthesis fallback
        cross = insights.get("cross_topics", [])
        synthesis = _rule_based_synthesis(insights, cross)
        insights["synthesis"] = synthesis
        logger.info("synthesizer.rule_based", cross_topics=len(cross), trace_id=state.trace_id)
        return state.model_copy(update={"insights": insights, "step_count": state.step_count + 1})

    # LLM synthesis
    try:
        synthesis = await _llm_synthesis(insights, hf_total, gh_total, state.granularity, state.date_ref, settings)
        insights["synthesis"] = synthesis
        logger.info(
            "synthesizer.llm_done",
            has_lien_ket=bool(synthesis.get("lien_ket_manh")),
            has_du_bao=bool(synthesis.get("du_bao")),
            trace_id=state.trace_id,
        )
    except Exception as exc:
        logger.warning("synthesizer.llm_failed", error=str(exc)[:120], trace_id=state.trace_id)
        cross = insights.get("cross_topics", [])
        insights["synthesis"] = _rule_based_synthesis(insights, cross)

    return state.model_copy(update={"insights": insights, "step_count": state.step_count + 1})


async def _llm_synthesis(insights: dict, hf_total: int, gh_total: int, granularity: str, date_ref: str, settings) -> dict:
    from langchain.prompts import PromptTemplate
    from langchain_core.output_parsers import JsonOutputParser

    gh = insights.get("github", {})
    cross_topics = insights.get("cross_topics", [])

    # Format breakout repos
    gh_breakout_lines = [
        f"{r['title']} — ⭐{r['stars']} ({r['velocity']:.1f}/day), lang: {r.get('language', '?')}, topics: {', '.join(r.get('topics', [])[:3])}"
        for r in gh.get("breakout_repos", [])
    ]
    hf_breakout_lines = [
        f"{p['title'][:70]} — {p['upvotes']} upvotes, novelty={p['novelty']:.2f}"
        for p in insights.get("breakout_papers", [])
    ]
    hf_gems_lines = [
        f"{p['title'][:70]} — novelty={p['novelty']:.2f}"
        for p in insights.get("hidden_gems", [])
    ]

    top_repo = gh.get("top_repo") or {}
    gh_top_str = f"{top_repo.get('title', '?')} ({top_repo.get('stars', 0)} stars)" if top_repo else "N/A"

    cross_str = ", ".join(cross_topics) if cross_topics else "(không có topic chung)"

    lc = insights.get("lifecycle_distribution", {})
    hf_lifecycle_str = ", ".join(f"{k}: {v}" for k, v in lc.items()) if lc else "N/A"

    prompt = PromptTemplate.from_file("core/prompts/synthesizer_v1.txt")
    chain = prompt | get_llm(settings, temperature=0.3) | JsonOutputParser()

    return await chain.ainvoke({
        "granularity": granularity,
        "date_ref": date_ref,
        "hf_total": hf_total,
        "hf_topic_velocity": _fmt_dict(insights.get("topic_velocity", {})),
        "hf_keyword_velocity": _fmt_dict(insights.get("keyword_velocity", {})),
        "hf_breakout": _fmt_list(hf_breakout_lines),
        "hf_gems": _fmt_list(hf_gems_lines),
        "hf_lifecycle": hf_lifecycle_str,
        "gh_total": gh_total,
        "gh_star_median": gh.get("star_median", 0),
        "gh_velocity_median": gh.get("velocity_median", 0.0),
        "gh_topic_velocity": _fmt_dict(gh.get("topic_velocity", {})),
        "gh_keyword_velocity": _fmt_dict(gh.get("keyword_velocity", {})),
        "gh_languages": _fmt_dict(gh.get("language_distribution", {})),
        "gh_breakout": _fmt_list(gh_breakout_lines),
        "gh_top_repo": gh_top_str,
        "cross_topics": cross_str,
    })


def _rule_based_synthesis(insights: dict, cross_topics: list) -> dict:
    """Fallback when LLM unavailable."""
    gh = insights.get("github", {})
    hf_topics = set(insights.get("topic_velocity", {}).keys())
    gh_topics = set(gh.get("topic_velocity", {}).keys())

    lien_ket = [f"**{t}** xuất hiện ở cả HF Papers lẫn GitHub repos." for t in cross_topics[:3]]

    only_hf = hf_topics - gh_topics
    only_gh = gh_topics - hf_topics
    phan_ky = []
    if only_hf:
        phan_ky.append(f"Nghiên cứu chú ý đến {', '.join(list(only_hf)[:3])} nhưng GitHub chưa có nhiều repo triển khai.")
    if only_gh:
        phan_ky.append(f"GitHub có nhiều repos về {', '.join(list(only_gh)[:3])} nhưng chưa thấy nhiều papers học thuật.")

    top_velocity = gh.get("top_velocity_repo")
    du_bao = []
    if top_velocity:
        du_bao.append(f"**{top_velocity['title']}** đang tăng {top_velocity['velocity']:.0f} stars/day — có thể bùng phát.")
    if cross_topics:
        du_bao.append(f"Topics {', '.join(cross_topics[:2])} có nền tảng cả lý thuyết lẫn thực chiến — nhiều khả năng tăng tốc.")

    return {
        "ket_luan_chung": f"Phát hiện {len(cross_topics)} topic chung giữa {insights.get('topic_velocity', {}) and 'HF Papers'} và GitHub repos.",
        "lien_ket_manh": lien_ket or ["Chưa đủ dữ liệu để xác định liên kết mạnh."],
        "phan_ky": phan_ky or ["Chưa phát hiện phân kỳ rõ ràng."],
        "co_hoi_noi_bat": [f"Xây dựng tool cho topic {t} có tiềm năng ứng dụng cao." for t in cross_topics[:2]],
        "du_bao": du_bao or ["Chưa đủ dữ liệu để dự báo."],
    }
