export const ACTIVE_JOB_STATUSES = new Set(["pending", "queued", "running"]);

export function isActiveJobStatus(status: string): boolean {
  return ACTIVE_JOB_STATUSES.has(status);
}
