from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field


class PaperSignal(BaseModel):
    paper_id: str
    title: str
    authors: list[str]
    abstract: str
    upvotes: int
    published_at: date
    topics: list[str]              # open-vocabulary, from LLM
    keywords: list[str]            # canonical technical terms
    novelty_score: float = 0.0              # PMI-based; negative = common topic pair, positive = unusual combination
    upvote_score: float = Field(ge=0.0)    # log1p(upvotes)
    lifecycle_phase: Optional[str] = None  # classified via scoring.py
    source: str = "hf"             # "hf" | "github"
    url: str = ""                  # paper/repo URL
    language: str = ""             # programming language (github only)
    star_velocity: float = 0.0     # stars/day (github only)
    raw_tags: list[str] = []       # raw GitHub API topic tags (github only); preserved before taxonomy mapping


class RepoSignal(BaseModel):
    repo_id: str                        # e.g. "owner/repo"
    name: str
    description: str = ""
    readme: str = ""                    # truncated README content (2000 chars)
    url: str
    stars: int
    forks: int
    language: str = ""
    topics: list[str]                   # GitHub topic tags
    keywords: list[str] = []            # extracted from description + README
    created_at: date
    pushed_at: date
    star_velocity: float = 0.0          # stars/day since creation
    novelty_score: float = 0.0          # PMI-based (same formula as PaperSignal)
    upvote_score: float = 0.0           # log1p(stars)
    lifecycle_phase: Optional[str] = None


class TrendReport(BaseModel):
    query: str
    granularity: Literal["daily", "weekly", "monthly"]
    date_ref: str
    papers: list[PaperSignal]
    top_topics: list[str]
    trending_keywords: list[str]
    topic_mapping: dict[str, list[str]]    # coarse → list of fine-grained
    summary: str
    citations: list[str]                   # chunk IDs
    insights: dict = {}                    # statistical analysis from analyzer node
    validation_score: float = 0.0          # web-grounded validation score (0–1)
    validation_passed: bool = False
    validation_notes: str = ""
    from_cache: bool = False               # True if served from DB cache
    generated_at: str
    agent_steps_used: int
    is_partial: bool = False               # True if agent hit max_steps


class AnalyzeRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=512)
    user_id: str
    granularity: Literal["daily", "weekly", "monthly"] = "daily"
    date_ref: str = Field(..., description="ISO date | week (2026-W16) | month (2026-04)")
    use_llm: bool = True            # False = skip LLM expert insights in analyzer
    github_token: str = ""          # user-provided GitHub PAT (optional)


class PaperSearchRequest(BaseModel):
    keyword: str = Field(..., min_length=1, max_length=200, description="Từ khoá tìm trong title + abstract")
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    min_upvotes: int = Field(default=0, ge=0)
    sort_by: Literal["upvotes", "novelty_score", "published_at"] = "upvotes"
    limit: int = Field(default=20, ge=1, le=100)


class PaperSearchResult(BaseModel):
    paper_id: str
    title: str
    authors: list[str]
    abstract: str
    upvotes: int
    published_at: date
    novelty_score: float
    upvote_score: float
    lifecycle_phase: Optional[str]
    url: str
    total_found: int
