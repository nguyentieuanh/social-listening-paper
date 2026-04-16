from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # HuggingFace
    hf_token: str = ""

    # GitHub
    github_token: str = ""

    # LLM — supports "anthropic" or "openai" (openai-compatible providers too)
    llm_provider: Literal["anthropic", "openai"] = "anthropic"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    llm_model: str = "claude-haiku-4-5-20251001"   # fast + cheap for high-volume scoring
    llm_base_url: str = ""                          # OpenAI-compatible base URL (e.g. Groq, Together, custom)
    embedding_model: str = "text-embedding-3-small"

    # Database
    database_url: str = "postgresql+asyncpg://user:pass@localhost:5432/hf_trend"

    # Agent config
    max_agent_steps: int = 15
    tool_timeout_seconds: int = 30
    top_k_retrieval: int = 10
    laplace_alpha: float = 0.5

    # Feature flags
    enable_novelty_scoring: bool = True
    enable_lifecycle_classify: bool = True
    enable_monthly_consolidation: bool = True
    use_jaccard_rerank: bool = True

    # When True: skip ALL LLM calls (keyword-based fallback everywhere).
    no_llm_mode: bool = False

    # When True: use LLM for per-paper topic labeling in scorer (slow, ~30s/paper).
    # Default False: use fast keyword classifier; LLM is only used in analyzer for expert insights.
    llm_for_scoring: bool = False

    environment: Literal["development", "staging", "production"] = "development"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "case_sensitive": False}


def get_llm(settings: "Settings" = None, temperature: float = 0):
    """Return the configured LangChain chat model."""
    if settings is None:
        settings = get_settings()
    if settings.llm_provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        kwargs = {"model": settings.llm_model, "temperature": temperature}
        if settings.anthropic_api_key:
            kwargs["anthropic_api_key"] = settings.anthropic_api_key
        # else: ChatAnthropic picks up ANTHROPIC_API_KEY from environment automatically
        return ChatAnthropic(**kwargs)
    kwargs = {"model": settings.llm_model, "temperature": temperature}
    if settings.openai_api_key:
        kwargs["api_key"] = settings.openai_api_key
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(**kwargs)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    """Clear cache and reload — useful after .env changes."""
    get_settings.cache_clear()
    return get_settings()
