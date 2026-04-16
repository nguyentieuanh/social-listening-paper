import json
import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import Depends, FastAPI, HTTPException

from agents.graph import build_graph
from core.config import Settings, get_settings
from core.schemas import AnalyzeRequest, PaperSearchRequest, PaperSearchResult, TrendReport
from db.engine import get_engine, get_session_factory

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.scheduler import start, stop
    start()
    yield
    stop()


app = FastAPI(title="HF Paper Trend Analyst", version="0.2.0", lifespan=lifespan)


@app.post("/analyze", response_model=TrendReport)
async def analyze(
    req: AnalyzeRequest,
    settings: Settings = Depends(get_settings),
) -> TrendReport:
    trace_id = str(uuid.uuid4())
    logger.info(
        "api.analyze",
        trace_id=trace_id,
        granularity=req.granularity,
        date_ref=req.date_ref,
        use_llm=req.use_llm,
    )

    # ── Cache lookup ──────────────────────────────────────────────────────────
    # Cache key encodes all factors that produce different results:
    #   ":gh"  — GitHub token present (HF-only vs HF+GitHub)
    #   ":nollm" — LLM insights disabled (rule-based vs LLM synthesis)
    cache_date_ref = req.date_ref
    if req.github_token:
        cache_date_ref += ":gh"
    if not req.use_llm:
        cache_date_ref += ":nollm"

    try:
        from db.repositories.report_cache_repo import ReportCacheRepository
        async with get_session_factory()() as session:
            repo = ReportCacheRepository(session)
            cached = await repo.get(req.granularity, cache_date_ref)
            if cached:
                report = TrendReport.model_validate_json(cached.report_json)
                report.from_cache = True
                logger.info(
                    "api.cache_hit",
                    granularity=req.granularity,
                    date_ref=cache_date_ref,
                    validation_score=cached.validation_score,
                    trace_id=trace_id,
                )
                return report
    except Exception as exc:
        logger.warning("api.cache_lookup_failed", error=str(exc)[:120], trace_id=trace_id)

    # ── Run pipeline ──────────────────────────────────────────────────────────
    graph = build_graph(settings)
    try:
        result = await graph.ainvoke(
            {
                "query": req.query,
                "user_id": req.user_id,
                "granularity": req.granularity,
                "date_ref": req.date_ref,
                "trace_id": trace_id,
                "use_llm_insights": req.use_llm,
                "github_token": req.github_token,
            }
        )
    except Exception as exc:
        logger.error("api.analyze_error", trace_id=trace_id, error=str(exc))
        raise HTTPException(status_code=500, detail="Analysis failed") from exc

    final: TrendReport | None = result.get("final_report")
    if final is None:
        raise HTTPException(status_code=500, detail="No report generated")

    # ── Cache save (if validation passed) ─────────────────────────────────────
    validation_passed = result.get("validation_passed", False)
    validation_score = result.get("validation_score", 0.0)
    web_evidence = result.get("web_evidence", [])

    if validation_passed:
        try:
            from db.repositories.report_cache_repo import ReportCacheRepository
            async with get_session_factory()() as session:
                repo = ReportCacheRepository(session)
                await repo.upsert(
                    granularity=req.granularity,
                    date_ref=cache_date_ref,
                    report_json=final.model_dump_json(),
                    validation_score=validation_score,
                    validation_notes=result.get("validation_notes", ""),
                    web_evidence=json.dumps([r.get("url", "") for r in web_evidence[:5]]),
                    llm_used=req.use_llm,
                )
                await session.commit()
            logger.info(
                "api.cache_saved",
                granularity=req.granularity,
                date_ref=cache_date_ref,
                validation_score=validation_score,
                trace_id=trace_id,
            )
        except Exception as exc:
            logger.warning("api.cache_save_failed", error=str(exc)[:120], trace_id=trace_id)
    else:
        logger.info(
            "api.cache_skipped",
            reason="validation_not_passed",
            score=validation_score,
            trace_id=trace_id,
        )

    return final


@app.post("/search", response_model=list[PaperSearchResult])
async def search_papers(req: PaperSearchRequest) -> list[PaperSearchResult]:
    """
    Tìm kiếm papers trong DB theo keyword — không chạy pipeline, trả kết quả ngay từ DB.
    Hữu ích để khám phá theo chủ đề cụ thể (security, code agent, watermark...).
    """
    try:
        from db.repositories.paper_repo import PaperRepository
        async with get_session_factory()() as session:
            repo = PaperRepository(session)
            records, total = await repo.search(
                keyword=req.keyword,
                date_from=req.date_from,
                date_to=req.date_to,
                min_upvotes=req.min_upvotes,
                sort_by=req.sort_by,
                limit=req.limit,
            )
        arxiv_base = "https://arxiv.org/abs/"
        return [
            PaperSearchResult(
                paper_id=r.paper_id,
                title=r.title,
                authors=[] if not r.authors else (
                    r.authors if isinstance(r.authors, list) else __import__("json").loads(r.authors)
                ),
                abstract=(r.abstract_sanitized or r.abstract_raw or "")[:400],
                upvotes=r.upvotes,
                published_at=r.published_at,
                novelty_score=r.novelty_score or 0.0,
                upvote_score=r.upvote_score or 0.0,
                lifecycle_phase=r.lifecycle_phase,
                url=arxiv_base + r.paper_id,
                total_found=total,
            )
            for r in records
        ]
    except Exception as exc:
        logger.error("api.search_error", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/scheduler/status")
async def scheduler_status() -> dict:
    """Xem trạng thái và lịch chạy các scheduled jobs."""
    from app.scheduler import _scheduler
    if not _scheduler or not _scheduler.running:
        return {"running": False, "jobs": []}
    jobs = []
    for job in _scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run": str(job.next_run_time) if job.next_run_time else None,
        })
    return {"running": True, "jobs": jobs}


@app.post("/scheduler/run/{job_id}")
async def scheduler_run_now(job_id: str) -> dict:
    """Trigger một job ngay lập tức (dùng để test hoặc catch-up thủ công)."""
    from app.scheduler import _scheduler
    if not _scheduler:
        raise HTTPException(status_code=503, detail="Scheduler not running")
    job = _scheduler.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    job.modify(next_run_time=__import__("datetime").datetime.now(__import__("datetime").timezone.utc))
    return {"triggered": job_id, "name": job.name}


@app.get("/health")
async def health() -> dict:
    """Check DB reachable before returning 200."""
    try:
        engine = get_engine()
        async with engine.connect():
            pass
        return {"status": "ok"}
    except Exception as exc:
        logger.error("health.db_unreachable", error=str(exc))
        raise HTTPException(status_code=503, detail="DB unreachable") from exc


@app.delete("/cache/{granularity}/{date_ref}")
async def invalidate_cache(granularity: str, date_ref: str) -> dict:
    """Invalidate cached report for a period — forces re-run on next query."""
    try:
        from db.repositories.report_cache_repo import ReportCacheRepository
        async with get_session_factory()() as session:
            repo = ReportCacheRepository(session)
            cached = await repo.get(granularity, date_ref)
            if cached:
                await session.delete(cached)
                await session.commit()
                return {"deleted": True, "granularity": granularity, "date_ref": date_ref}
            return {"deleted": False, "reason": "not found"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
