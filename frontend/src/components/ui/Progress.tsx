export function Progress({ value, label }: { value: number; label?: string }) {
  const bounded = Math.max(0, Math.min(100, value));
  return (
    <div
      aria-label={label ?? 'Progress'}
      aria-valuemax={100}
      aria-valuemin={0}
      aria-valuenow={Math.round(bounded)}
      className="progress"
      role="progressbar"
    >
      <div className="progress-bar" style={{ width: `${bounded}%` }} />
    </div>
  );
}
