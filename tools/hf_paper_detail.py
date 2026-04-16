from huggingface_hub import HfApi
from pydantic import BaseModel

from tools.base import BaseTool


class HfDetailArgs(BaseModel):
    paper_id: str   # arXiv ID, e.g. "2507.12345"


class HfDetailResult(BaseModel):
    paper_id: str
    title: str
    authors: list[str]
    abstract: str
    upvotes: int
    published_at: str
    pdf_url: str


class HfPaperDetailTool(BaseTool):
    name = "hf_paper_detail"
    timeout_seconds = 15

    async def _execute(self, args: HfDetailArgs) -> HfDetailResult:
        api = HfApi()
        paper = api.paper_info(args.paper_id)
        return HfDetailResult(
            paper_id=paper.id,
            title=paper.title,
            authors=[a.name for a in (paper.authors or [])],
            abstract=(paper.summary or "")[:2000],
            upvotes=paper.upvotes or 0,
            published_at=str(paper.publishedAt),
            pdf_url=f"https://arxiv.org/pdf/{paper.id}",
        )
