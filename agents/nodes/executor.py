import json
from datetime import date

import structlog

from agents.state import AgentState
from tools.hf_paper_fetcher import HfFetchArgs, HfPaperFetcherTool
from tools.hf_paper_detail import HfDetailArgs, HfPaperDetailTool
from tools.arxiv_fetcher import ArxivFetchArgs, ArxivFetcherTool
from tools.web_search import WebSearchArgs, WebSearchTool
from tools.github_trending_fetcher import GithubFetchArgs, GithubTrendingFetcherTool

logger = structlog.get_logger()

ALLOWED_TOOLS = {
    "hf_paper_fetcher",
    "hf_paper_detail",
    "arxiv_fetcher",
    "topic_cooccurrence",
    "web_search",
    "github_trending_fetcher",
}


class PolicyViolation(Exception):
    pass


def _validate_tool_call(tool_name: str) -> None:
    if tool_name not in ALLOWED_TOOLS:
        raise PolicyViolation(f"Tool '{tool_name}' not in allowlist")


_tool_registry = {
    "hf_paper_fetcher": HfPaperFetcherTool(),
    "hf_paper_detail": HfPaperDetailTool(),
    "arxiv_fetcher": ArxivFetcherTool(),
    "web_search": WebSearchTool(),
    "github_trending_fetcher": GithubTrendingFetcherTool(),
}

_args_registry = {
    "hf_paper_fetcher": HfFetchArgs,
    "hf_paper_detail": HfDetailArgs,
    "arxiv_fetcher": ArxivFetchArgs,
    "web_search": WebSearchArgs,
    "github_trending_fetcher": GithubFetchArgs,
}


async def run(state: AgentState) -> AgentState:
    """
    Execute all plan steps. Aggregates raw papers from fetch_papers steps.
    Other step types add to retrieved_chunks or errors list.
    """
    all_papers: list[dict] = list(state.raw_papers)
    errors: list[str] = list(state.errors)

    for step_str in state.plan:
        try:
            step = json.loads(step_str)
        except json.JSONDecodeError:
            errors.append(f"Invalid plan step JSON: {step_str[:100]}")
            continue

        action = step.get("action", "")
        try:
            _validate_tool_call(action)
        except PolicyViolation as exc:
            errors.append(str(exc))
            continue

        tool = _tool_registry.get(action)
        if tool is None:
            errors.append(f"No handler for tool: {action}")
            continue

        args_model = _args_registry[action]
        try:
            # Remove 'action' key before constructing args
            step_copy = {k: v for k, v in step.items() if k != "action"}
            args = args_model(**step_copy)
            result = await tool.run(args, state.trace_id)
        except Exception as exc:
            errors.append(f"{action} failed: {exc}")
            logger.error("executor.tool_error", tool=action, error=str(exc), trace_id=state.trace_id)
            continue

        if action == "hf_paper_fetcher":
            all_papers.extend(result.papers)
        elif action == "github_trending_fetcher":
            # Convert RepoSignal → raw paper dict compatible with scorer.
            # Use README as abstract (much richer than description).
            for repo in result.repos:
                # Compose content: description first, then README body
                content = repo.description or ""
                if repo.readme:
                    content = content + "\n\n" + repo.readme if content else repo.readme
                all_papers.append({
                    "id": f"gh:{repo.repo_id}",
                    "title": repo.name,
                    "authors": [repo.repo_id.split("/")[0]],
                    "abstract": content[:2000] or f"GitHub repo: {repo.repo_id}",
                    "upvotes": repo.stars,
                    "publishedAt": str(repo.created_at),
                    "topics": repo.topics,
                    "keywords": repo.keywords,
                    "source": "github",
                    "star_velocity": repo.star_velocity,
                    "forks": repo.forks,
                    "url": repo.url,
                    "language": repo.language,
                    "age_days": max(1, (date.today() - repo.created_at).days),
                })
        elif action in ("hf_paper_detail", "arxiv_fetcher"):
            all_papers.append(result.model_dump())

        logger.info("executor.step_done", action=action, trace_id=state.trace_id)

    return state.model_copy(
        update={
            "raw_papers": all_papers,
            "errors": errors,
            "step_count": state.step_count + 1,
        }
    )
