# Architecture

CrawlForge is a **modular monolith**.

## Layers

1. **API** (`crawlforge.api`) — FastAPI routes, validation, pagination, error mapping
2. **Application** (`crawlforge.application`) — thin use-case services
3. **Orchestration** — job queue, workers, retries, domain limits
4. **Scraping** — HTTPX / Playwright engines + URL safety
5. **Proxies** — registry, health, scoring, selection
6. **Detection / analytics** — classification and summaries
7. **Persistence** — SQLAlchemy models + Alembic (Postgres in deploy; SQLite in unit tests)

## Request flow

```text
API client / Dashboard
        │
        ▼
     FastAPI (/api/v1)
        │
        ▼
  JobOrchestrator / ProxyManager
        │
        ├─ DomainRateLimiter
        ├─ Proxy selection (optional)
        └─ ScrapeEngine (http|browser)
                │
                ▼
        DiagnosticsService
                │
                ▼
     Job/request/diagnostic events
                │
                ▼
        Analytics overview
```

## Design notes

- Core scraping logic is usable without the dashboard.
- Workers are in-process asyncio tasks for MVP; queue backends can evolve later.
- Analytics clearly separate measured facts from derived estimates.
