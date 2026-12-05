# API

Base URL (local): `http://127.0.0.1:8787`

Interactive docs: `/docs`

## Unversioned

- `GET /health` — liveness
- `GET /ready` — workers started + queue size

## `/api/v1`

### Jobs

- `POST /api/v1/jobs`
- `GET /api/v1/jobs`
- `GET /api/v1/jobs/{id}`
- `POST /api/v1/jobs/{id}/start`
- `POST /api/v1/jobs/{id}/cancel`
- `GET /api/v1/jobs/{id}/events`
- `GET /api/v1/jobs/{id}/diagnostics`

### Proxies

- `POST /api/v1/proxies`
- `GET /api/v1/proxies`
- `GET /api/v1/proxies/{id}`
- `DELETE /api/v1/proxies/{id}`
- `GET /api/v1/proxies/{id}/health`
- `GET /api/v1/proxies/{id}/score`
- `POST /api/v1/proxies/{id}/health-check`

### Analytics

- `GET /api/v1/analytics/overview?window_hours=24`
- `GET /api/v1/analytics/diagnostics/recent`

Collections use `offset` / `limit` pagination and return `{items,total,offset,limit}`.
