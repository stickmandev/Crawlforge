const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8787";
const API_KEY = process.env.NEXT_PUBLIC_API_KEY ?? "";

export type Job = {
  id: string;
  name: string;
  target_url: string;
  engine: string;
  status: string;
  attempt_count: number;
  error_summary: string | null;
  result_outcome: string | null;
  result_status_code: number | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
};

export type Proxy = {
  id: string;
  name: string;
  scheme: string;
  host: string;
  port: number;
  has_credentials: boolean;
  enabled: boolean;
  status: string;
  health_score: number;
  consecutive_failures: number;
};

export type Overview = {
  jobs: {
    total_jobs: number;
    success_count: number;
    failure_count: number;
    cancelled_count: number;
    average_attempts: number | null;
    average_duration_ms: number | null;
    meta: { window_start: string; window_end: string; aggregation_method: string };
  };
  requests: {
    total_requests: number;
    success_count: number;
    failure_count: number;
    average_duration_ms: number | null;
  };
  diagnostics: {
    total_diagnostics: number;
    by_category: Record<string, number>;
    rate_limit_signals: number;
    challenge_signals: number;
    access_denied_signals: number;
  };
  proxies: {
    total_proxies: number;
    enabled_count: number;
    average_health_score: number | null;
    by_status: Record<string, number>;
  };
  facts_vs_estimates: {
    measured_facts: string[];
    derived_estimates: string[];
  };
};

export type Page<T> = {
  items: T[];
  total: number;
  offset: number;
  limit: number;
};

export type Diagnostic = {
  id: string;
  job_id: string;
  category: string;
  confidence: number;
  evidence_summary: string;
  suggested_next_step: string;
  created_at: string;
};

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Content-Type", "application/json");
  if (API_KEY) headers.set("X-API-Key", API_KEY);

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`${response.status}: ${text}`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  overview: (windowHours = 24) =>
    apiFetch<Overview>(`/api/v1/analytics/overview?window_hours=${windowHours}`),
  jobs: (status?: string) =>
    apiFetch<Page<Job>>(`/api/v1/jobs${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  job: (id: string) => apiFetch<Job>(`/api/v1/jobs/${id}`),
  jobEvents: (id: string) => apiFetch<Page<Record<string, unknown>>>(`/api/v1/jobs/${id}/events`),
  jobDiagnostics: (id: string) => apiFetch<Page<Diagnostic>>(`/api/v1/jobs/${id}/diagnostics`),
  proxies: () => apiFetch<Page<Proxy>>("/api/v1/proxies"),
  recentDiagnostics: () => apiFetch<Page<Diagnostic>>("/api/v1/analytics/diagnostics/recent?limit=20"),
  createJob: (body: {
    name: string;
    target_url: string;
    start?: boolean;
  }) =>
    apiFetch<Job>("/api/v1/jobs", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  cancelJob: (id: string) =>
    apiFetch<Job>(`/api/v1/jobs/${id}/cancel`, { method: "POST" }),
};
