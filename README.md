# HF Paper Trend Analyst

Hệ thống **agentic** phân tích xu hướng nghiên cứu AI từ [HuggingFace Daily Papers](https://huggingface.co/papers) và GitHub Trending, được xây dựng trên nền tảng **LangGraph + LangChain + FastAPI + Streamlit**.

Scoring logic dựa trên các phát hiện thực nghiệm từ **[Paper Espresso](https://arxiv.org/abs/2604.04562)** (Du et al., 2026) — nghiên cứu chạy 35 tháng liên tục trên ~13,300 papers từ HF Daily Papers.

---

## Tính năng

- **Phân tích xu hướng** theo ngày / tuần / tháng với LLM expert insights
- **Novelty scoring** (PMI-based) — phát hiện tổ hợp chủ đề bất thường có khả năng viral
- **Lifecycle classification** — phân loại topic vào 5 giai đoạn Gartner Hype Cycle
- **GitHub Trending integration** — cross-signal giữa academic papers và practitioner repos
- **GitHub-exclusive trends** — xu hướng thực chiến (personal-assistant, local-llm, memory...) không bị bó buộc trong taxonomy học thuật
- **Tìm kiếm trong DB** — search papers theo keyword không cần chạy lại pipeline
- **Report caching** — tránh re-run pipeline cho cùng một period

---

## Kiến trúc

```
Request → FastAPI (app/api.py)
            │
            └── LangGraph pipeline (agents/graph.py)
                  planner → executor → scorer → analyzer → post_analyzer → critic → composer
                                │
                    ┌───────────┴───────────┐
                    │                       │
              HF Daily Papers          GitHub Trending
              (pagination/day)         (REST API)
```

**Luồng scoring:**
1. `scorer` — topic labeling (keyword classifier hoặc LLM), PMI novelty, lifecycle phase
2. `analyzer` — expert analysis + repo insights (parallel LLM calls via `asyncio.gather`)
3. `post_analyzer` — synthesizer ∥ validator (concurrent, validator có 30s timeout)
4. `critic` — citation grounding check
5. `composer` — build `TrendReport`

---

## Cài đặt

### Yêu cầu
- Python 3.12+
- PostgreSQL 16+ với extension `pgvector`
- LLM API key (OpenAI / Anthropic / OpenAI-compatible)

### Chạy với Docker (khuyến nghị)

```bash
cp infra/.env.example .env
# Chỉnh sửa .env với API keys của bạn

docker compose -f infra/docker-compose.yml up -d
```

API sẽ chạy tại `http://localhost:8000`.

### Chạy local (development)

```bash
# 1. Cài dependencies
pip install -e ".[dev]"

# 2. Cấu hình
cp infra/.env.example .env
# Điền API keys vào .env

# 3. Chạy PostgreSQL (cần pgvector)
docker run -d --name hf-pg \
  -e POSTGRES_USER=user -e POSTGRES_PASSWORD=pass -e POSTGRES_DB=hf_trend \
  -p 5432:5432 pgvector/pgvector:pg16

# 4. Migrate DB
alembic upgrade head

# 5. Chạy API
uvicorn app.api:app --reload --port 8001

# 6. Chạy UI (tab mới)
streamlit run app/ui.py --server.port 8501
```

---

## Cấu hình (.env)

| Biến | Mô tả | Mặc định |
|---|---|---|
| `LLM_PROVIDER` | `openai` hoặc `anthropic` | `openai` |
| `LLM_MODEL` | Model name | `gpt-4o` |
| `LLM_BASE_URL` | OpenAI-compatible endpoint (Groq, Together, v.v.) | _(OpenAI)_ |
| `OPENAI_API_KEY` | API key cho OpenAI / compatible provider | — |
| `ANTHROPIC_API_KEY` | API key cho Anthropic | — |
| `HF_TOKEN` | HuggingFace token (tùy chọn, tăng rate limit) | — |
| `GITHUB_TOKEN` | GitHub PAT (tùy chọn, bật GitHub Trending) | — |
| `DATABASE_URL` | PostgreSQL connection string | — |
| `NO_LLM_MODE` | `true` = chỉ dùng keyword statistics, không gọi LLM | `false` |
| `LLM_FOR_SCORING` | `true` = dùng LLM để label topics (chậm ~30s/paper) | `false` |

Xem đầy đủ tại [`infra/.env.example`](infra/.env.example).

---

## API Endpoints

```
POST /analyze          # Chạy pipeline phân tích xu hướng
POST /search           # Tìm kiếm papers trong DB theo keyword
GET  /health           # Health check
DELETE /cache/{gran}/{date_ref}  # Xoá cache một period
```

### Ví dụ `/analyze`

```bash
curl -X POST http://localhost:8001/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Xu hướng mới nhất về LLM Reasoning",
    "user_id": "user_01",
    "granularity": "daily",
    "date_ref": "2026-04-16",
    "use_llm": true
  }'
```

### Ví dụ `/search`

```bash
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{
    "keyword": "code agent",
    "sort_by": "upvotes",
    "limit": 10
  }'
```

---

## Scoring Logic (Paper Espresso)

| Metric | Formula | Ý nghĩa |
|---|---|---|
| `upvote_score` | `log1p(upvotes)` | Handle right-skewed distribution (skewness=5.28) |
| `novelty_score` | `-mean(PMI(t_i, t_j))` | Tổ hợp topic bất thường → 2× upvotes trung bình |
| `lifecycle_phase` | 5-phase Gartner (δ, β, ρ) | Vị trí trong Hype Cycle, không dùng LLM |

Lifecycle phases: `innovation_trigger` → `peak_of_inflated_expectations` → `trough_of_disillusionment` → `slope_of_enlightenment` → `plateau_of_productivity`

---

## External Dependencies

| Service | URL | Mục đích |
|---|---|---|
| HuggingFace API | `https://huggingface.co/api/daily_papers` | Nguồn paper chính |
| GitHub API | `https://api.github.com/search/repositories` | GitHub Trending repos |
| arXiv | `https://export.arxiv.org/abs/{id}` | Paper detail (optional) |
| LLM endpoint | Cấu hình qua `LLM_BASE_URL` | Expert insights |

---

## Cấu trúc thư mục

```
├── app/
│   ├── api.py          # FastAPI endpoints
│   ├── ui.py           # Streamlit UI
│   └── cli.py          # CLI: fetch, consolidate, lifecycle
├── agents/
│   ├── graph.py        # LangGraph StateGraph
│   ├── state.py        # AgentState (immutable)
│   └── nodes/          # planner, executor, scorer, analyzer, ...
├── core/
│   ├── schemas.py      # Pydantic models
│   ├── scoring.py      # PMI novelty, lifecycle, Jaccard
│   ├── policies.py     # Thresholds, windows
│   └── prompts/        # Versioned prompt templates
├── tools/              # HF fetcher, GitHub fetcher, arXiv, web search
├── db/
│   ├── models/         # SQLAlchemy models
│   ├── repositories/   # DB access layer
│   └── migrations/     # Alembic versions
├── rag/                # Chunker, embedder, retriever (BM25 + dense)
├── eval/               # Metrics, golden set, runner
└── infra/              # Dockerfile, docker-compose, .env.example
```

---

## References

- **Paper Espresso**: Du et al., *"Paper Espresso: Continuous Monitoring of AI Research Trends"*, arXiv:2604.04562, 2026
- **LangGraph**: [github.com/langchain-ai/langgraph](https://github.com/langchain-ai/langgraph)
- **HuggingFace Daily Papers**: [huggingface.co/papers](https://huggingface.co/papers)
