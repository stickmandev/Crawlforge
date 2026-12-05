# Configuration

Configuration is loaded from environment variables (see `.env.example`).

## Core

| Variable | Default | Notes |
|----------|---------|-------|
| `APP_ENV` | `development` | `development` / `test` / `staging` / `production` |
| `APP_HOST` | `127.0.0.1` | Bind host |
| `APP_PORT` | `8787` | Dedicated local API port |
| `DATABASE_URL` | local Postgres async URL | Host port `15432` by default |
| `REDIS_URL` | `redis://localhost:16379/0` | Dedicated local Redis port |
| `LOG_LEVEL` | `INFO` | |
| `LOG_JSON` | `false` | Structured JSON logs when true |

## Security

| Variable | Default | Notes |
|----------|---------|-------|
| `ALLOW_PRIVATE_NETWORKS` | `false` | Keep false in production |
| `MAX_REDIRECTS` | `5` | Each hop is SSRF-validated |
| `API_KEY` | empty | When set, require `X-API-Key` on `/api/v1` |
| `CORS_ORIGINS` | `http://localhost:3737` | Comma-separated |

## Orchestration / proxies

See `.env.example` for retry, domain concurrency, and proxy scoring knobs.
