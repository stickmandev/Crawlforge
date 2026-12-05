# Diagnostics and analytics

## Confidence rules

| Signal | Confidence |
|--------|------------|
| Exact status code match (403/429/5xx/4xx) | 0.90 |
| Outcome category mapping (timeout/network) | 0.80 |
| Body keyword markers only (captcha/challenge) | 0.55 |
| Status code + body markers | 0.95 |
| Structural heuristics (redirect host change, empty body) | 0.60 |

These values are signals, not proof of root cause.

## Aggregation rules

- Summaries require an explicit time window (`window_start` / `window_end`).
- Job duration uses `completed_at - started_at`; jobs missing either timestamp are excluded.
- Request latency ignores events with `duration_ms = null`.
- `p95` is returned only when there are at least **5** samples; otherwise `null`.
- Proxy summary is a point-in-time registry snapshot; `health_score` averages are derived estimates.
