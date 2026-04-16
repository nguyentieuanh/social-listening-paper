"""
Analyzer node — statistical + LLM expert insight extraction.

Sits between scorer and critic:
- Phase 1 (always): pure statistical analysis (topic velocity, breakout, gems, co-occurrence)
- Phase 2 (LLM mode): expert trend analysis via prompt trend_insight_v1.txt

In no_llm_mode: only Phase 1, generates rule-based Vietnamese signals.
"""

import asyncio
import json
import statistics
from collections import Counter

import structlog

from agents.state import AgentState
from core.config import get_llm, get_settings

logger = structlog.get_logger()


def _pct(n: int, total: int) -> int:
    return round(n / total * 100) if total else 0


def _compute_stats(papers) -> dict:
    """Phase 1: pure statistical analysis — always runs, no LLM."""
    total = len(papers)

    topic_counter: Counter = Counter()
    kw_counter: Counter = Counter()
    for p in papers:
        topic_counter.update(p.topics)
        kw_counter.update(p.keywords)

    upvotes_list = [p.upvotes for p in papers]
    upvote_median = statistics.median(upvotes_list)
    upvote_p90 = sorted(upvotes_list)[max(0, int(total * 0.9) - 1)]
    top_paper = max(papers, key=lambda p: p.upvotes)

    breakout = sorted(
        [p for p in papers if p.novelty_score > 0 and p.upvotes > upvote_median],
        key=lambda p: p.upvotes, reverse=True,
    )
    hidden_gems = sorted(
        [p for p in papers if p.novelty_score > 0 and p.upvotes <= upvote_median],
        key=lambda p: p.novelty_score, reverse=True,
    )

    lifecycle_dist = dict(Counter(p.lifecycle_phase for p in papers if p.lifecycle_phase))

    cooc: Counter = Counter()
    for p in papers:
        topics = sorted(p.topics)
        for i in range(len(topics)):
            for j in range(i + 1, len(topics)):
                cooc[(topics[i], topics[j])] += 1
    topic_cooccurrence = [
        {"topics": list(pair), "count": cnt}
        for pair, cnt in cooc.most_common(5)
    ]

    return {
        "total": total,
        "topic_velocity": dict(topic_counter.most_common(10)),
        "keyword_velocity": dict(kw_counter.most_common(10)),
        "upvote_median": int(upvote_median),
        "upvote_p90": int(upvote_p90),
        "top_paper": top_paper,
        "breakout": breakout[:5],
        "hidden_gems": hidden_gems[:5],
        "lifecycle_dist": lifecycle_dist,
        "topic_cooccurrence": topic_cooccurrence,
    }


def _compute_github_stats(repos) -> dict:
    """Statistical analysis specifically for GitHub repos."""
    total = len(repos)

    topic_counter: Counter = Counter()
    kw_counter: Counter = Counter()
    lang_counter: Counter = Counter()
    for r in repos:
        topic_counter.update(r.topics)
        kw_counter.update(r.keywords)
        if r.language:
            lang_counter[r.language] += 1

    stars_list = [r.upvotes for r in repos]
    velocities = [r.star_velocity for r in repos]
    star_median = int(statistics.median(stars_list)) if stars_list else 0
    velocity_median = round(statistics.median(velocities), 2) if velocities else 0.0

    # Breakout: high velocity repos (stars/day above median)
    breakout = sorted(
        [r for r in repos if r.star_velocity > velocity_median],
        key=lambda r: r.star_velocity, reverse=True,
    )[:5]

    # Top 5 by total stars
    top_by_stars = sorted(repos, key=lambda r: r.upvotes, reverse=True)[:5]

    # Native GitHub tags — raw API tags before taxonomy mapping
    # These surface practitioner-organic trends (e.g. "personal-assistant", "memory", "local-llm")
    # Filter out generic/non-AI tags (single words like "python", "awesome", etc.)
    _GENERIC_TAGS = {"python", "javascript", "typescript", "rust", "go", "java", "cpp",
                     "awesome", "awesome-list", "tutorial", "tools", "library", "api",
                     "cli", "web", "backend", "frontend", "open-source", "framework"}
    native_tag_counter: Counter = Counter()
    for r in repos:
        for tag in r.raw_tags:
            if tag.lower() not in _GENERIC_TAGS and len(tag) > 2:
                native_tag_counter[tag] += 1

    # Cross-signal: topics that appear in both GitHub repos AND HF papers
    top_repo_topics = set(list(topic_counter.keys())[:10])

    return {
        "total": total,
        "topic_velocity": dict(topic_counter.most_common(10)),
        "keyword_velocity": dict(kw_counter.most_common(10)),
        "language_distribution": dict(lang_counter.most_common(8)),
        "star_median": star_median,
        "velocity_median": velocity_median,
        "top_repo": max(repos, key=lambda r: r.upvotes) if repos else None,
        "top_velocity_repo": max(repos, key=lambda r: r.star_velocity) if repos else None,
        "breakout_repos": breakout,
        "top_repos_by_stars": top_by_stars,
        "native_tag_velocity": dict(native_tag_counter.most_common(30)),
        "top_repo_topics": top_repo_topics,
    }


def _build_rule_based_signals(stats: dict) -> list[str]:
    """Fallback signals when no LLM available."""
    signals = []
    total = stats["total"]
    topic_velocity = stats["topic_velocity"]
    lifecycle_dist = stats["lifecycle_dist"]
    topic_cooccurrence = stats["topic_cooccurrence"]
    top_paper = stats["top_paper"]

    if topic_velocity:
        top_topic, top_count = next(iter(topic_velocity.items()))
        signals.append(
            f"**{top_topic}** là chủ đề dẫn đầu với {top_count}/{total} papers ({_pct(top_count, total)}%)."
        )

    top3 = list(topic_velocity.keys())[:3]
    if top3:
        top3_count = sum(1 for p_topic_count in [stats["topic_velocity"].get(t, 0) for t in top3])
        concentration = "tập trung cao" if _pct(sum(stats["topic_velocity"].get(t, 0) for t in top3), total) > 70 else "đa dạng"
        signals.append(
            f"Top 3 topics ({', '.join(top3)}) — lĩnh vực đang {concentration}."
        )

    high_novelty_count = len(stats["breakout"]) + len(stats["hidden_gems"])
    if high_novelty_count:
        signals.append(
            f"{high_novelty_count} papers có topic combination bất thường (novelty > 0) — khả năng là hướng nghiên cứu mới."
        )

    if stats["breakout"]:
        signals.append(
            f"{len(stats['breakout'])} papers đạt cả **novelty cao lẫn upvote cao** — ứng viên xu hướng: \"{stats['breakout'][0].title[:60]}\"."
        )

    if stats["hidden_gems"]:
        signals.append(
            f"{len(stats['hidden_gems'])} papers **novelty cao nhưng upvote thấp** — tiềm năng bị bỏ qua: \"{stats['hidden_gems'][0].title[:60]}\"."
        )

    trigger_count = lifecycle_dist.get("innovation_trigger", 0)
    peak_count = lifecycle_dist.get("peak_of_inflated_expectations", 0)
    trough_count = lifecycle_dist.get("trough_of_disillusionment", 0)
    if trigger_count > total * 0.5:
        signals.append(
            f"{trigger_count}/{total} papers ở **Innovation Trigger** — lĩnh vực đang ở đầu chu kỳ hype."
        )
    if peak_count:
        signals.append(f"{peak_count} papers ở **Peak of Inflated Expectations** — hype có thể đã đạt đỉnh.")
    if trough_count:
        signals.append(f"{trough_count} papers ở **Trough of Disillusionment** — có thể sắp phục hồi.")

    signals.append(
        f"Upvote: median={stats['upvote_median']}, P90={stats['upvote_p90']}. "
        f"Dẫn đầu: \"{top_paper.title[:55]}\" ({top_paper.upvotes} ▲)."
    )

    if topic_cooccurrence:
        pair = topic_cooccurrence[0]
        signals.append(
            f"Cặp topic nổi bật: **{pair['topics'][0]}** + **{pair['topics'][1]}** ({pair['count']} papers) — hướng nghiên cứu giao thoa đang nổi."
        )

    return signals


async def _llm_expert_analysis(stats: dict, granularity: str, date_ref: str, settings) -> dict:
    """Phase 2: LLM expert analysis using trend_insight_v1.txt prompt."""
    from langchain.prompts import PromptTemplate
    from langchain_core.output_parsers import JsonOutputParser

    def _fmt_list(items: list) -> str:
        return "\n".join(f"  - {i}" for i in items) if items else "  (không có)"

    breakout_lines = [f"{p.title[:70]} ({p.upvotes} ▲, novelty={p.novelty_score:.2f})" for p in stats["breakout"]]
    gem_lines = [f"{p.title[:70]} ({p.upvotes} ▲, novelty={p.novelty_score:.2f})" for p in stats["hidden_gems"]]
    cooc_lines = [f"{p['topics'][0]} + {p['topics'][1]}: {p['count']} papers" for p in stats["topic_cooccurrence"]]

    prompt = PromptTemplate.from_file("core/prompts/trend_insight_v1.txt")
    chain = prompt | get_llm(settings, temperature=0.3) | JsonOutputParser()

    result = await chain.ainvoke({
        "granularity": granularity,
        "date_ref": date_ref,
        "total_papers": stats["total"],
        "topic_velocity": json.dumps(stats["topic_velocity"], ensure_ascii=False),
        "keyword_velocity": json.dumps(stats["keyword_velocity"], ensure_ascii=False),
        "lifecycle_distribution": json.dumps(stats["lifecycle_dist"], ensure_ascii=False),
        "topic_cooccurrence": _fmt_list(cooc_lines),
        "breakout_papers": _fmt_list(breakout_lines),
        "hidden_gems": _fmt_list(gem_lines),
        "upvote_median": stats["upvote_median"],
        "upvote_p90": stats["upvote_p90"],
        "top_paper_title": stats["top_paper"].title[:80],
        "top_paper_upvotes": stats["top_paper"].upvotes,
    })
    return result


async def _llm_repo_insights(top_repos: list[dict], settings) -> dict[str, str]:
    """
    Single batch LLM call to generate 1-2 sentence Vietnamese insights for top repos.
    Returns dict: repo_id → insight string.
    """
    from langchain.prompts import PromptTemplate
    from langchain_core.output_parsers import JsonOutputParser

    if not top_repos:
        return {}

    repos_input = [
        {
            "repo_id": r["repo_id"],
            "title": r["title"],
            "description": r.get("description", "")[:300],
            "topics": r.get("topics", [])[:4],
            "stars": r["stars"],
            "velocity": round(r.get("velocity", 0), 1),
            "language": r.get("language", ""),
        }
        for r in top_repos
    ]

    prompt = PromptTemplate.from_file("core/prompts/repo_insight_v1.txt")
    chain = prompt | get_llm(settings, temperature=0.3) | JsonOutputParser()
    result = await chain.ainvoke({"repos_json": json.dumps(repos_input, ensure_ascii=False)})
    return result.get("insights", {})


async def run(state: AgentState) -> AgentState:
    settings = get_settings()

    if not state.scored_papers:
        return state.model_copy(update={"insights": {}, "step_count": state.step_count + 1})

    # Split by source
    hf_papers = [p for p in state.scored_papers if p.source != "github"]
    gh_repos = [p for p in state.scored_papers if p.source == "github"]

    # Phase 1: statistical analysis (always)
    stats = _compute_stats(hf_papers if hf_papers else state.scored_papers)

    # Phase 2: LLM expert insights (only if enabled globally AND per-request)
    # _llm_expert_analysis and _llm_repo_insights are independent → run in parallel
    llm_insights: dict = {}
    repo_insights: dict[str, str] = {}
    top_repos_for_llm = sorted(gh_repos, key=lambda r: r.upvotes, reverse=True)[:5]
    if not settings.no_llm_mode and state.use_llm_insights:
        try:
            llm_insights, repo_insights = await asyncio.gather(
                _llm_expert_analysis(stats, state.granularity, state.date_ref, settings),
                _llm_repo_insights(
                    [
                        {
                            "repo_id": r.paper_id,
                            "title": r.title,
                            "description": r.abstract[:300] if r.abstract else "",
                            "topics": r.topics[:4],
                            "stars": r.upvotes,
                            "velocity": round(r.star_velocity, 1),
                            "language": r.language,
                        }
                        for r in top_repos_for_llm
                    ],
                    settings,
                ),
            )
            logger.info(
                "analyzer.llm_done",
                has_trend=bool(llm_insights.get("xu_huong_chinh")),
                repo_insights=len(repo_insights),
                trace_id=state.trace_id,
            )
        except Exception as exc:
            logger.warning("analyzer.llm_failed", error=str(exc)[:120], trace_id=state.trace_id)

    # Build final signals: LLM output takes priority, fallback to rule-based
    if llm_insights:
        signals = []
        if llm_insights.get("xu_huong_chinh"):
            signals.append(f"🔭 **Xu hướng chính:** {llm_insights['xu_huong_chinh']}")
        for point in llm_insights.get("diem_noi_bat", []):
            signals.append(f"📌 {point}")
        for opp in llm_insights.get("co_hoi_ung_dung", []):
            signals.append(f"🚀 **Cơ hội ứng dụng:** {opp}")
        for warn in llm_insights.get("canh_bao", []):
            signals.append(f"⚠️ **Cảnh báo:** {warn}")
    else:
        signals = _build_rule_based_signals(stats)

    # GitHub stats
    gh_stats = _compute_github_stats(gh_repos) if gh_repos else {}

    # Cross-signal: topics appearing in both HF papers and GitHub repos
    cross_topics = []
    github_exclusive_trends: list[dict] = []
    if gh_stats:
        hf_topics = set(stats["topic_velocity"].keys())
        gh_topics = gh_stats.get("top_repo_topics", set())
        cross_topics = sorted(hf_topics & gh_topics)

        # GitHub-exclusive native tags: practitioner trends NOT in HF taxonomy
        # e.g. "personal-assistant", "memory", "local-llm", "second-brain"
        hf_vocab = set(
            t.lower().replace(" ", "-")
            for t in list(stats["topic_velocity"].keys()) + list(stats["keyword_velocity"].keys())
        )
        native_tags = gh_stats.get("native_tag_velocity", {})
        github_exclusive_trends = [
            {"tag": tag, "count": cnt}
            for tag, cnt in native_tags.items()
            if tag.lower().replace(" ", "-") not in hf_vocab and cnt >= 2
        ][:20]

    insights = {
        # HF Papers analysis
        "topic_velocity": stats["topic_velocity"],
        "keyword_velocity": stats["keyword_velocity"],
        "upvote_median": stats["upvote_median"],
        "upvote_p90": stats["upvote_p90"],
        "top_paper": {
            "paper_id": stats["top_paper"].paper_id,
            "title": stats["top_paper"].title,
            "upvotes": stats["top_paper"].upvotes,
        },
        "breakout_papers": [
            {"paper_id": p.paper_id, "title": p.title, "upvotes": p.upvotes, "novelty": round(p.novelty_score, 3)}
            for p in stats["breakout"]
        ],
        "hidden_gems": [
            {"paper_id": p.paper_id, "title": p.title, "upvotes": p.upvotes, "novelty": round(p.novelty_score, 3)}
            for p in stats["hidden_gems"]
        ],
        "lifecycle_distribution": stats["lifecycle_dist"],
        "topic_cooccurrence": stats["topic_cooccurrence"],
        # GitHub repos analysis
        "github": {
            "total": gh_stats.get("total", 0),
            "topic_velocity": gh_stats.get("topic_velocity", {}),
            "keyword_velocity": gh_stats.get("keyword_velocity", {}),
            "language_distribution": gh_stats.get("language_distribution", {}),
            "star_median": gh_stats.get("star_median", 0),
            "velocity_median": gh_stats.get("velocity_median", 0.0),
            "top_repo": {
                "repo_id": gh_stats["top_repo"].paper_id,
                "title": gh_stats["top_repo"].title,
                "stars": gh_stats["top_repo"].upvotes,
                "url": gh_stats["top_repo"].url,
            } if gh_stats.get("top_repo") else None,
            "top_velocity_repo": {
                "repo_id": gh_stats["top_velocity_repo"].paper_id,
                "title": gh_stats["top_velocity_repo"].title,
                "stars": gh_stats["top_velocity_repo"].upvotes,
                "velocity": gh_stats["top_velocity_repo"].star_velocity,
                "url": gh_stats["top_velocity_repo"].url,
            } if gh_stats.get("top_velocity_repo") else None,
            "breakout_repos": [
                {
                    "repo_id": r.paper_id,
                    "title": r.title,
                    "stars": r.upvotes,
                    "velocity": r.star_velocity,
                    "language": r.language,
                    "topics": r.topics[:4],
                    "url": r.url,
                }
                for r in gh_stats.get("breakout_repos", [])
            ],
            "top_repos_by_stars": [
                {
                    "repo_id": r.paper_id,
                    "title": r.title,
                    "stars": r.upvotes,
                    "velocity": r.star_velocity,
                    "language": r.language,
                    "topics": r.topics[:4],
                    "url": r.url,
                    "description": r.abstract[:200].strip() if r.abstract else "",
                    "insight": repo_insights.get(r.paper_id, ""),
                }
                for r in gh_stats.get("top_repos_by_stars", [])
            ],
        } if gh_stats else {},
        # Cross-signal: topics appearing in both HF + GitHub
        "cross_topics": cross_topics,
        # GitHub-exclusive practitioner trends (not in HF taxonomy)
        "github_exclusive_trends": github_exclusive_trends,
        # LLM + rule-based
        "llm_analysis": llm_insights,
        "signals": signals,
    }

    logger.info(
        "analyzer.done",
        hf_papers=len(hf_papers),
        gh_repos=len(gh_repos),
        cross_topics=len(cross_topics),
        signals=len(signals),
        llm_used=bool(llm_insights),
        trace_id=state.trace_id,
    )

    return state.model_copy(update={"insights": insights, "step_count": state.step_count + 1})
