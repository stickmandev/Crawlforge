"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { BusyIndicator } from "@/components/BusyIndicator";
import { StatusBadge } from "@/components/StatusBadge";
import { api, type Diagnostic, type Job } from "@/lib/api";
import { isActiveJobStatus } from "@/lib/job-status";

const POLL_MS = 1500;

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const [job, setJob] = useState<Job | null>(null);
  const [events, setEvents] = useState<Record<string, unknown>[]>([]);
  const [diagnostics, setDiagnostics] = useState<Diagnostic[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  const load = useCallback(async (id: string) => {
    const [jobResp, eventResp, diagResp] = await Promise.all([
      api.job(id),
      api.jobEvents(id),
      api.jobDiagnostics(id),
    ]);
    setJob(jobResp);
    setEvents(eventResp.items);
    setDiagnostics(diagResp.items);
    return jobResp;
  }, []);

  useEffect(() => {
    if (!params.id) return;
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        await load(params.id);
        if (!cancelled) setError(null);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load job");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [params.id, load]);

  const active = job ? isActiveJobStatus(job.status) : false;

  useEffect(() => {
    if (!params.id || !active || cancelling) return;
    const timer = window.setInterval(() => {
      void load(params.id).catch(() => {
        /* keep showing last known state */
      });
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [params.id, active, cancelling, load]);

  async function cancel() {
    if (!job || cancelling) return;
    setCancelling(true);
    setError(null);
    setActionMessage("Cancelling job…");
    try {
      const updated = await api.cancelJob(job.id);
      setJob(updated);
      setActionMessage(`Job is now ${updated.status}.`);
      await load(job.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cancel failed");
      setActionMessage(null);
    } finally {
      setCancelling(false);
    }
  }

  return (
    <main className="stack">
      <p>
        <Link className="action" href="/jobs" data-testid="back-to-jobs">
          ← Jobs
        </Link>
      </p>

      <div className="status-line" aria-live="polite" data-testid="job-detail-status">
        {loading ? <BusyIndicator label="Loading job…" size="md" /> : null}
        {!loading && actionMessage ? <span>{actionMessage}</span> : null}
        {!loading && !actionMessage && active ? (
          <BusyIndicator label={`Job is ${job?.status}…`} />
        ) : null}
      </div>

      {error ? (
        <p className="error" role="alert" data-testid="job-detail-error">
          {error}
        </p>
      ) : null}

      {loading && !job ? (
        <section className="panel empty-state" data-testid="job-detail-loading">
          <BusyIndicator label="Fetching job details…" size="md" />
        </section>
      ) : null}

      {job ? (
        <>
          <section className="hero-panel" data-testid="job-detail">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                gap: "1rem",
                flexWrap: "wrap",
              }}
            >
              <div>
                <h1 style={{ margin: 0 }} data-testid="job-detail-name">
                  {job.name}
                </h1>
                <p className="mono muted">{job.target_url}</p>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                  <StatusBadge status={job.status} />
                  {active ? (
                    <span className="muted mono" data-testid="job-in-progress">
                      in progress
                    </span>
                  ) : null}
                </div>
              </div>
              {active ? (
                <button
                  className="secondary"
                  onClick={() => {
                    void cancel();
                  }}
                  disabled={cancelling}
                  data-testid="cancel-job"
                  aria-busy={cancelling}
                >
                  {cancelling ? (
                    <BusyIndicator label="Cancelling…" />
                  ) : (
                    "Cancel"
                  )}
                </button>
              ) : null}
            </div>
          </section>

          <section className="grid split">
            <article className="panel">
              <h2 style={{ marginTop: 0 }}>Request events</h2>
              {events.length === 0 ? (
                <p className="muted" data-testid="events-empty">
                  {active
                    ? "Waiting for request events…"
                    : "No request events recorded."}
                </p>
              ) : (
                <table className="table" data-testid="events-table">
                  <thead>
                    <tr>
                      <th>Outcome</th>
                      <th>Status</th>
                      <th>Duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {events.map((event) => (
                      <tr key={String(event.id)}>
                        <td className="mono">{String(event.outcome_category)}</td>
                        <td className="mono">
                          {String(event.status_code ?? "—")}
                        </td>
                        <td className="mono">
                          {String(event.duration_ms ?? "—")} ms
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </article>
            <article className="panel stack">
              <h2 style={{ marginTop: 0 }}>Diagnostics</h2>
              {diagnostics.map((item) => (
                <div key={item.id}>
                  <div className="badge warn">
                    {item.category} · {(item.confidence * 100).toFixed(0)}%
                  </div>
                  <p style={{ margin: "0.4rem 0" }}>{item.evidence_summary}</p>
                  <p className="muted">{item.suggested_next_step}</p>
                </div>
              ))}
              {diagnostics.length === 0 ? (
                <p className="muted" data-testid="diagnostics-empty">
                  No diagnostic signals for this job.
                </p>
              ) : null}
            </article>
          </section>
        </>
      ) : null}
    </main>
  );
}
