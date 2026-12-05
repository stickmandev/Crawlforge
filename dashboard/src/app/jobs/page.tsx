"use client";

import Link from "next/link";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { BusyIndicator } from "@/components/BusyIndicator";
import { StatusBadge } from "@/components/StatusBadge";
import { api, type Job } from "@/lib/api";
import { isActiveJobStatus } from "@/lib/job-status";

const POLL_MS = 1500;

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [status, setStatus] = useState("");
  const [name, setName] = useState("sample-job");
  const [url, setUrl] = useState("https://example.com");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [filtering, setFiltering] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const statusRef = useRef(status);
  const submittingRef = useRef(false);

  statusRef.current = status;

  const load = useCallback(async (nextStatus = statusRef.current) => {
    const page = await api.jobs(nextStatus || undefined);
    setJobs(page.items);
    return page.items;
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        await load();
        if (!cancelled) setError(null);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load jobs");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [load]);

  const hasActiveJobs = jobs.some((job) => isActiveJobStatus(job.status));

  useEffect(() => {
    if (!hasActiveJobs || submitting) return;
    const timer = window.setInterval(() => {
      void load()
        .then((items) => {
          if (!items.some((job) => isActiveJobStatus(job.status))) {
            setActionMessage((current) =>
              current && /is (pending|queued|running)/i.test(current)
                ? "In-progress jobs finished."
                : current,
            );
          }
        })
        .catch(() => {
          /* keep last known list while polling */
        });
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs, submitting, load]);

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    if (submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);
    setError(null);
    setActionMessage("Starting job…");
    try {
      const created = await api.createJob({
        name,
        target_url: url,
        start: true,
      });
      setJobs((prev) => [created, ...prev.filter((job) => job.id !== created.id)]);
      if (isActiveJobStatus(created.status)) {
        setActionMessage(`Job “${created.name}” is ${created.status}…`);
      } else {
        setActionMessage(`Job “${created.name}” finished as ${created.status}.`);
      }
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create job");
      setActionMessage(null);
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  async function onFilterChange(value: string) {
    setStatus(value);
    setFiltering(true);
    setError(null);
    try {
      await load(value);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Filter failed");
    } finally {
      setFiltering(false);
    }
  }

  const busy = loading || filtering || submitting;
  const listMessage = loading
    ? "Loading jobs…"
    : filtering
      ? "Updating filter…"
      : hasActiveJobs
        ? "Watching in-progress jobs…"
        : null;

  return (
    <main className="stack">
      <section className="hero-panel">
        <h1 style={{ margin: 0 }}>Jobs</h1>
        <p className="muted">Create, filter, and inspect extraction jobs.</p>
      </section>

      <section className="panel">
        <form className="form-row" onSubmit={onCreate} aria-busy={submitting}>
          <label className="label-action">
            <div className="label mono">Name</div>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              disabled={submitting}
              data-testid="job-name"
            />
          </label>
          <label className="label-action">
            <div className="label mono">Target URL</div>
            <input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              required
              disabled={submitting}
              data-testid="job-url"
            />
          </label>
          <button
            type="submit"
            disabled={submitting}
            data-testid="run-job"
            aria-busy={submitting}
          >
            {submitting ? (
              <BusyIndicator label="Starting…" />
            ) : (
              "Run job"
            )}
          </button>
        </form>
        <div className="status-line" aria-live="polite" data-testid="jobs-status">
          {actionMessage || listMessage ? (
            <span className="busy-inline">
              {submitting || filtering || loading || hasActiveJobs ? (
                <span className="spinner" aria-hidden="true" />
              ) : null}
              <span>{actionMessage ?? listMessage}</span>
            </span>
          ) : null}
        </div>
        {error ? (
          <p className="error" role="alert" data-testid="jobs-error">
            {error}
          </p>
        ) : null}
      </section>

      <section className="panel stack" aria-busy={busy}>
        <label className="label-action" style={{ maxWidth: "16rem" }}>
          <div className="label mono">Filter status</div>
          <select
            value={status}
            disabled={submitting || filtering}
            data-testid="job-status-filter"
            onChange={(e) => {
              void onFilterChange(e.target.value);
            }}
          >
            <option value="">all</option>
            <option value="pending">pending</option>
            <option value="queued">queued</option>
            <option value="running">running</option>
            <option value="succeeded">succeeded</option>
            <option value="failed">failed</option>
            <option value="cancelled">cancelled</option>
          </select>
        </label>

        {loading ? (
          <div className="empty-state" data-testid="jobs-loading">
            <BusyIndicator label="Loading jobs…" size="md" />
          </div>
        ) : jobs.length === 0 ? (
          <p className="muted empty-state" data-testid="jobs-empty">
            No jobs yet. Run one above to see it here.
          </p>
        ) : (
          <table className="table" data-testid="jobs-table">
            <thead>
              <tr>
                <th>Job</th>
                <th>Status</th>
                <th>Outcome</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => {
                const active = isActiveJobStatus(job.status);
                return (
                  <tr
                    key={job.id}
                    data-testid={`job-row-${job.id}`}
                    data-active={active ? "true" : "false"}
                    className={active ? "row-active" : undefined}
                  >
                    <td>
                      <Link
                        className="action"
                        href={`/jobs/${job.id}`}
                        data-testid={`job-link-${job.id}`}
                      >
                        {job.name}
                      </Link>
                      <div className="muted mono">{job.target_url}</div>
                    </td>
                    <td>
                      <StatusBadge status={job.status} />
                      {active ? (
                        <span className="muted mono" style={{ marginLeft: "0.5rem" }}>
                          in progress
                        </span>
                      ) : null}
                    </td>
                    <td className="mono">{job.result_outcome ?? "—"}</td>
                    <td className="mono">
                      {new Date(job.created_at).toLocaleString()}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </section>
    </main>
  );
}
