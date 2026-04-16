import httpx
from pydantic import BaseModel

from tools.base import BaseTool, ToolError


class ArxivFetchArgs(BaseModel):
    arxiv_id: str


class ArxivFetchResult(BaseModel):
    arxiv_id: str
    title: str
    abstract: str
    authors: list[str]
    published: str


class ArxivFetcherTool(BaseTool):
    name = "arxiv_fetcher"
    timeout_seconds = 15

    _BASE = "https://export.arxiv.org/abs/"

    async def _execute(self, args: ArxivFetchArgs) -> ArxivFetchResult:
        url = f"{self._BASE}{args.arxiv_id}"
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                raise ToolError(
                    "HTTP_ERROR",
                    retryable=resp.status_code >= 500,
                    message=f"arXiv returned {resp.status_code} for {args.arxiv_id}",
                )
        # Parse the plain text / HTML response for abstract
        # Real implementation would use arXiv API; this is a minimal stub
        return ArxivFetchResult(
            arxiv_id=args.arxiv_id,
            title="",
            abstract="",
            authors=[],
            published="",
        )
