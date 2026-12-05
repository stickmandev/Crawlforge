---
title: "CrawlForge: scraping ops with proxy health and anti-bot observability"
published: false
description: "Building open-source job orchestration, proxy scoring, and diagnostic signals for extraction workflows that have to be operated, not just fetched."
tags: webscraping, python, fastapi, opensource, proxies
---

# CrawlForge: scraping ops with proxy health and anti-bot observability

Most scraping projects start the same way: a script, a URL list, and hope.

That works until it doesn’t. One domain rate-limits you, a proxy dies quietly, retries loop forever, or nobody can answer a simple question: **what happened on the last 50 runs?**

I built **[CrawlForge](https://github.com/stickmandev/Crawlforge)** to treat scraping like an operations problem, not just a fetch problem.

> CrawlForge is open-source scraping infrastructure with job orchestration, proxy-pool health, and anti-bot **observability**. It is not a CAPTCHA bypass tool.

## What I actually needed

For my own work I kept wanting the same five things:

- a job that can be queued, started, cancelled, and inspected later
- URL safety so I don’t accidentally point the worker at private network targets
- a proxy list with health that isn’t just vibes
- some classification when responses look like rate limits / denials / challenges
- a UI I can open without SSH-ing into a box

CrawlForge is a modular monolith that puts those together: FastAPI, HTTPX, optional Playwright, Postgres, Redis, and a small Next.js dashboard.

## Screenshots

### Overview

![CrawlForge overview](./screenshots/overview.png)

This page is deliberately a bit opinionated. It shows measured counts separately from derived estimates (averages, health scores). I’ve been burned by dashboards that mix those and make thin data look authoritative.

### Jobs

![Jobs list](./screenshots/jobs.png)

You create a job, give it a URL, hit run. While it’s working the UI should say so. I learned that the hard way after double-clicking “Run job” and creating duplicates because nothing looked busy.

### Job detail

![Job detail](./screenshots/job-detail.png)

Here’s where I spend time when something breaks: request events (outcome, status code, duration) and diagnostics if a classifier fired. Extracted fields live on the API response for now:

```http
GET /api/v1/jobs/{id}
```

The dashboard is stronger on ops than on pretty data tables. That’s a tradeoff I’m fine with for v0.1, and also something I want to improve.

### Proxies

![Proxy pool](./screenshots/proxies.png)

Proxies are registered in the pool, credentials don’t leak into list/get payloads, and there’s a basic health score used for selection. One thing that bit me while writing the README screenshots: I added a fake demo proxy, left it enabled, and suddenly healthy sites started failing with DNS/`network_error` because traffic was being sent through a host that doesn’t exist. Obvious in hindsight. Easy to miss when you’re staring at the wrong layer.

## How it’s wired

```text
Dashboard / API client
        │
        ▼
     FastAPI (/api/v1)
        │
        ▼
  JobOrchestrator + ProxyManager
        │
        ├─ domain rate limits
        ├─ proxy selection (optional)
        └─ scrape engine (http or browser)
                │
                ▼
        diagnostics + request events
                │
                ▼
           analytics overview
```

Nothing magical. The scraping engines can be used without the dashboard. Workers are in-process asyncio for the MVP. Private/loopback targets are blocked by default. Redirects get re-checked so a 302 can’t walk you into an internal IP.

## Stack

| Layer | Choice |
|------|--------|
| API | FastAPI |
| HTTP scrape | HTTPX |
| Browser scrape | Playwright |
| DB | PostgreSQL (+ Alembic) |
| Cache / broker | Redis |
| Dashboard | Next.js |
| Local ports | API `8787`, UI `3737` |

## Running it locally

```bash
cp .env.example .env
docker compose up -d postgres redis

cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn crawlforge.main:app --reload --host 127.0.0.1 --port 8787
```

```bash
cd dashboard
cp .env.local.example .env.local
npm install && npm run dev
```

Then:

```bash
curl -sS -X POST http://127.0.0.1:8787/api/v1/jobs \
  -H 'Content-Type: application/json' \
  -d '{"name":"demo","target_url":"https://example.com","start":true}'
```

I usually smoke-test against `example.com` first, then `books.toscrape.com` or `quotes.toscrape.com` when I want a page with more structure.

## Stuff I got wrong / noticed while building

Busy states matter. If the button doesn’t change, people click again.

Proxy selection is load-bearing. A bad enabled proxy can make every job look like “the internet is broken.”

Be careful with averages on small samples. That’s why the overview tries to label estimates as estimates.

I also kept the scope narrow on purpose. No “bypass anti-bot” marketing. SSRF guards stay on by default. If that makes the project less flashy, fine. I’d rather it be usable without being reckless.

## Where it is now

v0.1.0 has the MVP loop: engines, jobs, proxies, diagnostics, analytics, API, dashboard, Compose, backend tests, and Playwright coverage for the main dashboard actions.

Things I still want:

- show extracted data properly in the job UI
- a queue setup that survives multi-worker deploys better
- better proxy history and selection strategies

If you try it, the repo is here: [https://github.com/stickmandev/Crawlforge](https://github.com/stickmandev/Crawlforge). MIT licensed. Feedback on the job model and diagnostic categories is especially useful.

And the usual reminder: use this for authorized collection. Site terms and laws are still on you.
