from pydantic import BaseModel, Field

from tools.base import BaseTool, ToolError


class WebSearchArgs(BaseModel):
    query: str = Field(..., max_length=256)
    max_results: int = Field(5, ge=1, le=10)


class WebSearchResult(BaseModel):
    results: list[dict]   # [{title, url, snippet}]


class WebSearchTool(BaseTool):
    """
    Web search via duckduckgo_search library.
    Read-only — does NOT post or modify any external service.
    """

    name = "web_search"
    timeout_seconds = 15

    async def _execute(self, args: WebSearchArgs) -> WebSearchResult:
        try:
            from ddgs import DDGS
        except ImportError:
            try:
                from duckduckgo_search import DDGS
            except ImportError as e:
                raise ToolError("MISSING_DEP", retryable=False, message="ddgs not installed") from e

        import asyncio

        def _sync_search():
            with DDGS() as ddgs:
                return list(ddgs.text(args.query, max_results=args.max_results))

        try:
            raw = await asyncio.to_thread(_sync_search)
        except Exception as e:
            raise ToolError("SEARCH_FAILED", retryable=True, message=str(e)) from e

        results = [
            {
                "title": r.get("title", "")[:200],
                "url": r.get("href", ""),
                "snippet": r.get("body", "")[:500],
            }
            for r in raw
        ]
        return WebSearchResult(results=results)
