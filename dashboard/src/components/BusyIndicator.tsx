export function BusyIndicator({
  label,
  size = "sm",
}: {
  label?: string;
  size?: "sm" | "md";
}) {
  return (
    <span className={`busy-inline busy-${size}`} role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      {label ? <span>{label}</span> : <span className="sr-only">Loading</span>}
    </span>
  );
}
