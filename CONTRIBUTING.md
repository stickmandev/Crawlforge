# Contributing to CrawlForge

Thanks for helping improve CrawlForge.

## Ground rules

- Keep changes focused and tested.
- Do not scrape arbitrary third-party sites in tests; use local fixtures/ASGI apps.
- Never commit secrets (`.env`, credentials, API keys).
- Prefer responsible collection defaults: rate limits, SSRF guards, and redaction.

## Workflow

1. Open or select an issue.
2. Discuss significant design changes before implementation.
3. Create a focused branch.
4. Add or update tests with your change.
5. Run formatting, linting, and tests.
6. Update docs when behavior or setup changes.
7. Open a pull request describing the change and how you verified it.

## Local development

```bash
cp .env.example .env
docker compose up -d postgres redis

cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium   # only needed for browser engine tests/examples
alembic upgrade head
pytest ../tests -v
ruff check crawlforge ../tests
ruff format crawlforge ../tests
```

Dashboard:

```bash
cd dashboard
cp .env.local.example .env.local
npm install
npm run dev
```

## Pull requests

Include:

- What changed and why
- Test commands run
- Any docs updates
- Notes on security-sensitive behavior (URL validation, secrets, retries)
