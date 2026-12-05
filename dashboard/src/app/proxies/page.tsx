"use client";

import { useEffect, useState } from "react";
import { BusyIndicator } from "@/components/BusyIndicator";
import { StatusBadge } from "@/components/StatusBadge";
import { api, type Page, type Proxy } from "@/lib/api";

export default function ProxiesPage() {
  const [error, setError] = useState<string | null>(null);
  const [proxies, setProxies] = useState<Page<Proxy> | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const page = await api.proxies();
        if (cancelled) return;
        setProxies(page);
        setError(null);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load proxies");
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
    <main className="stack">
      <section className="hero-panel">
        <h1 style={{ margin: 0 }}>Proxies</h1>
        <p className="muted">
          Pool status and health scores. Health score is a derived estimate;
          enabled/status fields are measured.
        </p>
        {loading ? (
          <div className="status-line" data-testid="proxies-loading">
            <BusyIndicator label="Loading proxies…" size="md" />
          </div>
        ) : null}
        {error ? (
          <p className="error" role="alert" data-testid="proxies-error">
            {error}
          </p>
        ) : null}
      </section>

      <section className="panel">
        {loading ? (
          <div className="empty-state" data-testid="proxies-loading-panel">
            <BusyIndicator label="Fetching proxy pool…" size="md" />
          </div>
        ) : (
          <>
            <table className="table" data-testid="proxies-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Endpoint</th>
                  <th>Status</th>
                  <th>Score (est.)</th>
                  <th>Failures</th>
                </tr>
              </thead>
              <tbody>
                {(proxies?.items ?? []).map((proxy) => (
                  <tr key={proxy.id} data-testid={`proxy-row-${proxy.id}`}>
                    <td>
                      {proxy.name}
                      {proxy.has_credentials ? (
                        <div className="muted mono">credentials on file</div>
                      ) : null}
                    </td>
                    <td className="mono">
                      {proxy.scheme}://{proxy.host}:{proxy.port}
                    </td>
                    <td>
                      <StatusBadge status={proxy.status} />
                    </td>
                    <td className="mono">{proxy.health_score.toFixed(3)}</td>
                    <td className="mono">{proxy.consecutive_failures}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {(proxies?.items.length ?? 0) === 0 && !error ? (
              <p className="muted empty-state" data-testid="proxies-empty">
                No proxies registered yet.
              </p>
            ) : null}
          </>
        )}
      </section>
    </main>
  );
}
