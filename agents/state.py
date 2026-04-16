from typing import Literal, Optional

from pydantic import BaseModel, Field

from core.schemas import PaperSignal, TrendReport


class AgentState(BaseModel):
    # Input
    query: str
    user_id: str
    trace_id: str
    granularity: Literal["daily", "weekly", "monthly"]
    date_ref: str
    github_token: str = ""   # user-provided token (overrides settings)

    # Working memory
    plan: list[str] = Field(default_factory=list)
    raw_papers: list[dict] = Field(default_factory=list)
    scored_papers: list[PaperSignal] = Field(default_factory=list)
    retrieved_chunks: list[dict] = Field(default_factory=list)

    # Control
    step_count: int = 0
    errors: list[str] = Field(default_factory=list)
    needs_repair: bool = False
    repair_attempts: int = 0
    use_llm_insights: bool = True   # per-request flag: use LLM in analyzer node

    # Validation
    validation_score: float = 0.0
    validation_passed: bool = False
    validation_notes: str = ""
    validation_details: dict = Field(default_factory=dict)
    web_evidence: list[dict] = Field(default_factory=list)

    # Output
    draft_report: Optional[str] = None
    citations: list[str] = Field(default_factory=list)
    insights: dict = Field(default_factory=dict)
    final_report: Optional[TrendReport] = None
    is_complete: bool = False
