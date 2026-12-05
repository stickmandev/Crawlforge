# CrawlForge

**Open-source scraping infrastructure with proxy ops and anti-bot observability.**

CrawlForge helps you **run**, **manage**, and **observe** web extraction jobs — HTTP or browser engine, proxy pool health, retries, request events, and diagnostic signals when sites rate-limit or challenge you.

It is built for operators and scrapers who care about reliability and visibility, not for bypassing CAPTCHAs or paywalls.

**Status:** v0.1.0 — MVP (milestones 1–7)

<p align="center">
  <img src="docs/screenshots/overview.png" alt="CrawlForge operations overview" width="900" />
</p>

## Why it exists

Most scraping stacks stop at “fetch the page.” Production work also needs:

- job lifecycle (queue → run → succeed/fail/cancel)
- proxy registry and health-aware selection
- clear signals when you hit rate limits, denials, or challenges
- an API + dashboard so runs are inspectable

CrawlForge packages those pieces in one modular monolith.

## Features

| Area | What you get |
|------|----------------|
| Scraping | HTTPX HTTP engine + optional Playwright browser engine |
| Safety | SSRF URL/redirect guards; private networks blocked by default |
| Proxies | Registry, credential redaction, health scoring, selection |
| Jobs | Concurrency limits, bounded retries, request event history |
| Diagnostics | Classifiers for rate-limit / challenge / access-denied style signals |
| Analytics | Overview counts with facts vs estimates labeled separately |
| Surfaces | Versioned REST API (`/api/v1`), OpenAPI, Next.js dashboard |

## Screenshots

| Overview | Jobs |
|----------|------|
| ![Overview](docs/screenshots/overview.png) | ![Jobs](docs/screenshots/jobs.png) |

| Job detail | Proxies |
|------------|---------|
| ![Job detail](docs/screenshots/job-detail.png) | ![Proxies](docs/screenshots/proxies.png) |

## Stack

| Area | Technology |
|------|------------|
| Core | Python 3.11+ |
| API | FastAPI |
| HTTP client | HTTPX |
| Browser | Playwright |
| Database | PostgreSQL |
| Cache / broker | Redis |
| Dashboard | Next.js + React |
| Containers | Docker Compose |

**Local ports (dedicated):** API `8787` · Dashboard `3737` · Postgres host `15432` · Redis host `16379`

## Quick start

### Prerequisites

- Python 3.11+
- Docker and Docker Compose (PostgreSQL + Redis)
- Node.js 20+ (dashboard)

### 1. Environment

```bash
cp .env.example .env
```

### 2. Infrastructure

```bash
docker compose up -d postgres redis
```

Optional full API container:

```bash
docker compose --profile full up --build api
```

### 3. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium   # optional, for browser engine
alembic upgrade head
uvicorn crawlforge.main:app --reload --host 127.0.0.1 --port 8787
```

- Health: http://127.0.0.1:8787/health  
- OpenAPI: http://127.0.0.1:8787/docs  

### 4. Dashboard

```bash
cd dashboard
cp .env.local.example .env.local
npm install
npm run dev
```

Dashboard: http://127.0.0.1:3737

### 5. Smoke-test a job

```bash
curl -sS -X POST http://127.0.0.1:8787/api/v1/jobs \
  -H 'Content-Type: application/json' \
  -d '{"name":"demo","target_url":"https://example.com","start":true}'
```

Then open **Jobs** in the dashboard, click the job, and inspect status, request events, and diagnostics. Full JSON (including `result_extracted`) is on `GET /api/v1/jobs/{id}`.

Good first targets: `https://example.com`, `https://books.toscrape.com`, `https://quotes.toscrape.com`.

## Tests

Backend:

```bash
cd backend && source .venv/bin/activate && cd .. && pytest -q
```

Dashboard (Playwright):

```bash
cd dashboard
npx playwright install chromium chromium-headless-shell
npm run test:e2e
```

## Project layout

```text
backend/crawlforge/   # API, scraping, proxies, orchestration, diagnostics
tests/                # Unit + integration tests
docs/                 # Architecture, API, screenshots
examples/             # Small reproducible scripts
docker/               # Container assets
dashboard/            # Next.js operational UI
```

## Documentation

- [Article: scraping ops & observability](./docs/article-crawlforge-observability.md) — draft for Dev.to / Hashnode
- [Development](./docs/development.md)
- [Architecture](./docs/architecture.md)
- [Configuration](./docs/configuration.md)
- [API](./docs/api.md)
- [Diagnostics](./docs/diagnostics.md)
- [Changelog](./CHANGELOG.md)
- [Contributing](./CONTRIBUTING.md)
- [Code of Conduct](./CODE_OF_CONDUCT.md)
- [Project specification](./CrawlForge_Project_Documentation%20(1).md)

## Responsible use

CrawlForge is for **authorized, responsible** data collection. It does **not** aim to circumvent CAPTCHAs, paywalls, or site security controls. You are responsible for complying with laws and site terms.

## License

MIT — see [LICENSE](./LICENSE).
