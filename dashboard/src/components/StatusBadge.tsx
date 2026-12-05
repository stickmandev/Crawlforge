export function StatusBadge({ status }: { status: string }) {
  const tone =
    status === "succeeded" || status === "healthy"
      ? "ok"
      : status === "failed" || status === "unhealthy" || status === "quarantined"
        ? "fail"
        : status === "running" || status === "queued"
          ? "warn pulse"
          : "";

  return <span className={`badge ${tone}`}>{status}</span>;
}
