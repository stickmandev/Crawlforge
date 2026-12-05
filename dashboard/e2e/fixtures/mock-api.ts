import type { Page, Route } from "@playwright/test";

export type MockJob = {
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

export type MockProxy = {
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

type MockOptions = {
  initialJobs?: MockJob[];
  initialProxies?: MockProxy[];
  createDelayMs?: number;
  listDelayMs?: number;
  detailDelayMs?: number;
  overviewDelayMs?: number;
  proxiesDelayMs?: number;
  createStatus?: string;
  failCreate?: boolean;
  failOverview?: boolean;
};

function pageOf<T>(items: T[]) {
  return { items, total: items.length, offset: 0, limit: 100 };
}

function overviewFrom(jobs: MockJob[], proxies: MockProxy[]) {
  const success = jobs.filter((j) => j.status === "succeeded").length;
  const failure = jobs.filter((j) => j.status === "failed").length;
  const cancelled = jobs.filter((j) => j.status === "cancelled").length;
  return {
    jobs: {
      total_jobs: jobs.length,
      success_count: success,
      failure_count: failure,
      cancelled_count: cancelled,
      average_attempts: jobs.length
        ? jobs.reduce((sum, j) => sum + j.attempt_count, 0) / jobs.length
        : null,
      average_duration_ms: null,
      meta: {
        window_start: new Date(0).toISOString(),
        window_end: new Date().toISOString(),
        aggregation_method: "count",
      },
    },
    requests: {
      total_requests: jobs.length,
      success_count: success,
      failure_count: failure,
      average_duration_ms: 120,
    },
    diagnostics: {
      total_diagnostics: 0,
      by_category: {},
      rate_limit_signals: 0,
      challenge_signals: 0,
      access_denied_signals: 0,
    },
    proxies: {
      total_proxies: proxies.length,
      enabled_count: proxies.filter((p) => p.enabled).length,
      average_health_score: proxies.length
        ? proxies.reduce((sum, p) => sum + p.health_score, 0) / proxies.length
        : null,
      by_status: {},
    },
    facts_vs_estimates: {
      measured_facts: ["job counts", "request counts"],
      derived_estimates: ["proxy health score"],
    },
  };
}

export function makeJob(partial: Partial<MockJob> & Pick<MockJob, "id" | "name">): MockJob {
  return {
    target_url: "https://example.com",
    engine: "http",
    status: "succeeded",
    attempt_count: 1,
    error_summary: null,
    result_outcome: "success",
    result_status_code: 200,
    created_at: new Date().toISOString(),
    started_at: new Date().toISOString(),
    completed_at: new Date().toISOString(),
    ...partial,
  };
}

export async function installMockApi(page: Page, options: MockOptions = {}) {
  const jobs: MockJob[] = [...(options.initialJobs ?? [])];
  const proxies: MockProxy[] = [...(options.initialProxies ?? [])];
  const events = new Map<string, Record<string, unknown>[]>();
  const diagnostics = new Map<string, Record<string, unknown>[]>();
  let createCount = 0;

  const fulfillJson = async (route: Route, status: number, body: unknown) => {
    await route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify(body),
    });
  };

  await page.route(/http:\/\/127\.0\.0\.1:8787\/api\/v1\/.*/, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const { pathname } = url;
    const method = request.method();

    if (pathname === "/api/v1/analytics/overview" && method === "GET") {
      if (options.overviewDelayMs) {
        await new Promise((resolve) => setTimeout(resolve, options.overviewDelayMs));
      }
      if (options.failOverview) {
        await fulfillJson(route, 500, { detail: "overview failed" });
        return;
      }
      await fulfillJson(route, 200, overviewFrom(jobs, proxies));
      return;
    }

    if (pathname === "/api/v1/analytics/diagnostics/recent" && method === "GET") {
      await fulfillJson(route, 200, pageOf([]));
      return;
    }

    if (pathname === "/api/v1/proxies" && method === "GET") {
      if (options.proxiesDelayMs) {
        await new Promise((resolve) => setTimeout(resolve, options.proxiesDelayMs));
      }
      await fulfillJson(route, 200, pageOf(proxies));
      return;
    }

    if (pathname === "/api/v1/jobs" && method === "GET") {
      if (options.listDelayMs) {
        await new Promise((resolve) => setTimeout(resolve, options.listDelayMs));
      }
      const status = url.searchParams.get("status");
      const filtered = status ? jobs.filter((job) => job.status === status) : jobs;
      await fulfillJson(route, 200, pageOf(filtered));
      return;
    }

    if (pathname === "/api/v1/jobs" && method === "POST") {
      createCount += 1;
      if (options.failCreate) {
        await fulfillJson(route, 400, { detail: "create failed" });
        return;
      }
      if (options.createDelayMs) {
        await new Promise((resolve) => setTimeout(resolve, options.createDelayMs));
      }
      const body = request.postDataJSON() as {
        name: string;
        target_url: string;
        start?: boolean;
      };
      const created = makeJob({
        id: `job-${createCount}`,
        name: body.name,
        target_url: body.target_url,
        status: options.createStatus ?? "running",
        result_outcome: null,
        result_status_code: null,
        completed_at: null,
      });
      jobs.unshift(created);
      events.set(created.id, []);
      diagnostics.set(created.id, []);

      // Simulate progress on subsequent list/detail polls.
      if (created.status === "running") {
        setTimeout(() => {
          const idx = jobs.findIndex((job) => job.id === created.id);
          if (idx >= 0 && jobs[idx].status === "running") {
            jobs[idx] = {
              ...jobs[idx],
              status: "succeeded",
              result_outcome: "success",
              result_status_code: 200,
              completed_at: new Date().toISOString(),
            };
            events.set(created.id, [
              {
                id: `evt-${created.id}`,
                outcome_category: "success",
                status_code: 200,
                duration_ms: 88,
              },
            ]);
          }
        }, 1200);
      }

      await fulfillJson(route, 201, created);
      return;
    }

    const jobMatch = pathname.match(/^\/api\/v1\/jobs\/([^/]+)(?:\/(events|diagnostics|cancel))?$/);
    if (jobMatch) {
      const jobId = jobMatch[1];
      const action = jobMatch[2];
      const job = jobs.find((item) => item.id === jobId);
      if (!job) {
        await fulfillJson(route, 404, { detail: "not found" });
        return;
      }

      if (!action && method === "GET") {
        if (options.detailDelayMs) {
          await new Promise((resolve) => setTimeout(resolve, options.detailDelayMs));
        }
        await fulfillJson(route, 200, job);
        return;
      }
      if (action === "events" && method === "GET") {
        if (options.detailDelayMs) {
          await new Promise((resolve) => setTimeout(resolve, options.detailDelayMs));
        }
        await fulfillJson(route, 200, pageOf(events.get(jobId) ?? []));
        return;
      }
      if (action === "diagnostics" && method === "GET") {
        if (options.detailDelayMs) {
          await new Promise((resolve) => setTimeout(resolve, options.detailDelayMs));
        }
        await fulfillJson(route, 200, pageOf(diagnostics.get(jobId) ?? []));
        return;
      }
      if (action === "cancel" && method === "POST") {
        await new Promise((resolve) => setTimeout(resolve, 200));
        const updated = {
          ...job,
          status: "cancelled",
          error_summary: "cancelled",
          completed_at: new Date().toISOString(),
        };
        const idx = jobs.findIndex((item) => item.id === jobId);
        jobs[idx] = updated;
        await fulfillJson(route, 200, updated);
        return;
      }
    }

    await fulfillJson(route, 404, { detail: `unhandled mock path ${method} ${pathname}` });
  });

  return {
    jobs,
    proxies,
    getCreateCount: () => createCount,
  };
}
