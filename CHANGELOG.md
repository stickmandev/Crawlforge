# Changelog

All notable changes to CrawlForge are documented here.

## [0.1.0] - 2025-11-26

### Added

- Project foundation: FastAPI app, settings, structured logging, SQLAlchemy models, Alembic migrations, Docker Compose, CI
- Scraping engines: HTTPX and Playwright adapters with shared result models and offline extraction helpers
- SSRF URL validation with private/loopback/link-local blocking and safe redirect hop checks
- Proxy intelligence: registry, credential redaction, health checks, scoring, selection strategies
- Job orchestration: lifecycle, concurrency, bounded retries, domain rate limits, request events, restart recovery
- Diagnostics and analytics: response classifiers, confidence rules, operational summaries
- Versioned HTTP API under `/api/v1` with OpenAPI docs
- Next.js operational dashboard (overview, jobs, proxies)
- Open-source docs: README, CONTRIBUTING, CODE_OF_CONDUCT, architecture/configuration notes

### Security

- Optional `API_KEY` for `/api/v1`
- Proxy secrets never returned in public API payloads
- Redirect destinations re-validated before follow
