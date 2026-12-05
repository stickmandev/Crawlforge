# Development guide

## Prerequisites

- Python 3.11+
- Docker / Docker Compose (PostgreSQL and Redis)

## Local setup

```bash
cp .env.example .env
docker compose up -d postgres redis

cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
```

## Running the API

```bash
cd backend
uvicorn crawlforge.main:app --reload --host 127.0.0.1 --port 8787
```

## Tests

Always add or update tests with code changes.

```bash
cd backend
pytest ../tests -v
ruff check crawlforge ../tests
ruff format crawlforge ../tests
```

Unit tests use in-memory SQLite and do not require Docker.

## Migrations

```bash
cd backend
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## Scraping engines

```bash
# HTTP example (no external network)
python examples/http_extract.py

# Browser example (requires Chromium)
playwright install chromium
python examples/browser_extract.py
```

Private/loopback targets are blocked by default (`ALLOW_PRIVATE_NETWORKS=false`).
Enable only for local development and controlled tests.

## Proxy pool

```bash
PYTHONPATH=backend python examples/proxy_pool.py
```

Health score formula:

`score = success_rate * success_weight + latency_score * latency_weight`

where `latency_score = max(0, 1 - avg_latency_ms / latency_budget_ms)`.

Quarantined / disabled proxies are excluded from selection. Credentials are stored
behind opaque references and never appear in public list/get payloads.

## Job orchestration

```bash
PYTHONPATH=backend python examples/job_orchestration.py
```

Jobs move through `pending → queued → running → succeeded|failed|cancelled`.
Retries are bounded and skip access-denied / rate-limit responses. Worker restarts
mark interrupted `running` jobs as failed with a clear error summary.

## Diagnostics and analytics

```bash
PYTHONPATH=backend python examples/diagnostics_analytics.py
```

Classifiers emit conservative signals (category + confidence + evidence + suggested next step).
Analytics summaries always include `meta.window_start/window_end`, aggregation method, and
missing-data policy. Percentiles are `null` until at least 5 samples exist.

## API and dashboard

Versioned API lives under `/api/v1` (OpenAPI at `/docs`). Optional `API_KEY` enables
`X-API-Key` auth for `/api/v1` while `/health` stays open.

Set `CORS_ORIGINS` to both dashboard hosts you use (defaults in `.env.example`):

`http://localhost:3737,http://127.0.0.1:3737`

```bash
# API
cd backend && uvicorn crawlforge.main:app --reload --host 127.0.0.1 --port 8787

# Dashboard
cd dashboard && cp .env.local.example .env.local && npm install && npm run dev
```

Dashboard e2e (Playwright):

```bash
cd dashboard
npx playwright install chromium chromium-headless-shell
npm run test:e2e
```

Refresh README screenshots (API + dashboard must be running):

```bash
cd dashboard && node scripts/capture-screenshots.mjs
```

## Release checklist

- [ ] `pytest -q`
- [ ] `ruff check` + `ruff format --check`
- [ ] `cd dashboard && npm run test:e2e`
- [ ] `docker compose up -d postgres redis`
- [ ] `docker compose --profile full up --build api` (optional)
- [ ] Dashboard `npm run build`
- [ ] No secrets in git status

## Current status

v0.1.0 is out: SSRF hardening, e2e coverage, Docker Compose, and the first public docs pass.




