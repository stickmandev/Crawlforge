"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { BusyIndicator } from "@/components/BusyIndicator";
import { StatusBadge } from "@/components/StatusBadge";
import { api, type Diagnostic, type Job, type Overview, type Page } from "@/lib/api";

export default function OverviewPage() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [jobs, setJobs] = useState<Page<Job> | null>(null);
  const [diagnostics, setDiagnostics] = useState<Page<Diagnostic> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const [nextOverview, nextJobs, nextDiagnostics] = await Promise.all([
          api.overview(24),
          api.jobs(),
          api.recentDiagnostics(),
        ]);
        if (cancelled) return;
        setOverview(nextOverview);
        setJobs(nextJobs);
        setDiagnostics(nextDiagnostics);
        setError(null);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load overview");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <main>
      <section className="hero-panel">
        <h1 style={{ margin: 0, letterSpacing: "-0.03em" }}>Operations pulse</h1>
        <p className="muted" style={{ marginTop: "0.5rem", maxWidth: "40rem" }}>
          Measured job outcomes, request counts, and diagnostic signals for the
          last 24 hours. Derived scores are labeled separately from facts.
        </p>
        {loading ? (
          <div className="status-line" data-testid="overview-loading">
            <BusyIndicator label="Loading overview…" size="md" />
          </div>
        ) : null}
        {error ? (
          <p className="error" role="alert" data-testid="overview-error">
            {error}
          </p>
        ) : null}
      </section>

      {overview ? (
        <>
          <section className="grid stats" style={{ marginBottom: "1rem" }}>
            <article className="panel stat" data-testid="stat-jobs">
              <div className="label">Jobs</div>
              <div className="value">{overview.jobs.total_jobs}</div>
              <div className="muted mono">
                {overview.jobs.success_count} ok · {overview.jobs.failure_count}{" "}
                failed
              </div>
            </article>
            <article className="panel stat" data-testid="stat-requests">
              <div className="label">Requests</div>
              <div className="value">{overview.requests.total_requests}</div>
              <div className="muted mono">
                avg {overview.requests.average_duration_ms ?? "—"} ms
              </div>
            </article>
            <article className="panel stat" data-testid="stat-diagnostics">
              <div className="label">Diagnostics</div>
              <div className="value">{overview.diagnostics.total_diagnostics}</div>
              <div className="muted mono">
                {overview.diagnostics.rate_limit_signals} rate-limit ·{" "}
                {overview.diagnostics.challenge_signals} challenge
              </div>
            </article>
            <article className="panel stat" data-testid="stat-proxies">
              <div className="label">Proxies</div>
              <div className="value">{overview.proxies.total_proxies}</div>
              <div className="muted mono">
                score est. {overview.proxies.average_health_score ?? "—"}
              </div>
            </article>
          </section>

          <section className="grid split">
            <article className="panel">
              <h2 style={{ marginTop: 0 }}>Recent jobs</h2>
              {(jobs?.items ?? []).length === 0 ? (
                <p className="muted" data-testid="overview-jobs-empty">
                  No jobs yet.
                </p>
              ) : (
                <table className="table" data-testid="overview-jobs-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Status</th>
                      <th>Attempts</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(jobs?.items ?? []).slice(0, 8).map((job) => (
                      <tr key={job.id}>
                        <td>
                          <Link
                            className="action"
                            href={`/jobs/${job.id}`}
                            data-testid={`overview-job-${job.id}`}
                          >
                            {job.name}
                          </Link>
                          <div className="muted mono">{job.target_url}</div>
                        </td>
                        <td>
                          <StatusBadge status={job.status} />
                        </td>
                        <td className="mono">{job.attempt_count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </article>

            <article className="panel stack">
              <h2 style={{ marginTop: 0 }}>Facts vs estimates</h2>
              <div className="note">
                <strong>Measured:</strong>{" "}
                {overview.facts_vs_estimates.measured_facts.join(", ")}
              </div>
              <div className="note">
                <strong>Derived:</strong>{" "}
                {overview.facts_vs_estimates.derived_estimates.join(", ")}
              </div>
              <h3>Latest diagnostics</h3>
              {(diagnostics?.items ?? []).slice(0, 5).map((item) => (
                <div key={item.id}>
                  <div className="badge warn">{item.category}</div>
                  <div className="muted" style={{ marginTop: "0.35rem" }}>
                    {item.evidence_summary}
                  </div>
                </div>
              ))}
              {(diagnostics?.items.length ?? 0) === 0 ? (
                <p className="muted" data-testid="overview-diagnostics-empty">
                  No diagnostic signals in memory yet.
                </p>
              ) : null}
            </article>
          </section>
        </>
      ) : null}
    </main>
  );
}
