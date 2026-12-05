# CrawlForge Backend

Python package for the CrawlForge scraping engine, API, orchestration, and persistence layers.

## Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Tests

From the repository root (or with `testpaths` configured):

```bash
cd backend
pytest ../tests -v
```

## Run API (local)

```bash
uvicorn crawlforge.main:app --reload --host 127.0.0.1 --port 8787
```
