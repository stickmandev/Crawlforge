# CrawlForge

Scraping ops toolkit: run extraction jobs, track proxy health, and inspect failures when sites rate-limit or challenge you.

HTTPX and optional Playwright under the hood, plus a FastAPI API and a small Next.js dashboard. Built for visibility and reliability, not for bypassing CAPTCHAs or paywalls.

**v0.1.0**

<p align="center">
  <img src="docs/screenshots/overview.png" alt="CrawlForge operations overview" width="900" />
</p>

## What it does

- Run scrape jobs (queue → run → succeed / fail / cancel)
- Keep a proxy registry with health scoring and selection
- Record request events and diagnostic signals
- Expose everything over `/api/v1` and a local dashboard
- Block private-network targets by default (SSRF-ish footguns)

## Screenshots

| Overview | Jobs |
|----------|------|
| ![Overview](docs/screenshots/overview.png) | ![Jobs](docs/screenshots/jobs.png) |

| Job detail | Proxies |
|------------|---------|
| ![Job detail](docs/screenshots/job-detail.png) | ![Proxies](docs/screenshots/proxies.png) |

## Stack

Python 3.11+, FastAPI, HTTPX, Playwright, PostgreSQL, Redis, Next.js, Docker Compose.

Local ports: API `8787`, dashboard `3737`, Postgres `15432`, Redis `16379`.

## Quick start

```bash
cp .env.example .env
docker compose up -d postgres redis

cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium   # optional
alembic upgrade head
uvicorn crawlforge.main:app --reload --host 127.0.0.1 --port 8787
```

```bash
cd dashboard
cp .env.local.example .env.local
npm install
npm run dev
```

- API health: http://127.0.0.1:8787/health
- OpenAPI: http://127.0.0.1:8787/docs
- Dashboard: http://127.0.0.1:3737

Smoke test:

```bash
curl -sS -X POST http://127.0.0.1:8787/api/v1/jobs \
  -H 'Content-Type: application/json' \
  -d '{"name":"demo","target_url":"https://example.com","start":true}'
```

Then open Jobs in the dashboard. Full JSON (including `result_extracted`) is on `GET /api/v1/jobs/{id}`.

Good first targets: `example.com`, `books.toscrape.com`, `quotes.toscrape.com`.

## Tests

```bash
cd backend && source .venv/bin/activate && cd .. && pytest -q
```

```bash
cd dashboard
npx playwright install chromium chromium-headless-shell
npm run test:e2e
```

## Layout

```text
backend/crawlforge/   # API, scraping, proxies, orchestration, diagnostics
dashboard/            # Next.js UI
tests/                # backend tests
docs/                 # architecture, API notes, screenshots
examples/             # small scripts
```

## Docs

- [Write-up](./docs/article-crawlforge-observability.md)
- [Development](./docs/development.md)
- [Architecture](./docs/architecture.md)
- [Configuration](./docs/configuration.md)
- [API](./docs/api.md)
- [Diagnostics](./docs/diagnostics.md)
- [Spec](./docs/spec.md)
- [Changelog](./CHANGELOG.md)
- [Contributing](./CONTRIBUTING.md)

## Responsible use

For authorized data collection only. This project does not try to circumvent CAPTCHAs, paywalls, or site security controls. You’re responsible for laws and site terms.

## License

MIT. See [LICENSE](./LICENSE).
