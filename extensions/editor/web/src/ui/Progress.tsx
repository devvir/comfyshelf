/** How far some work has got, 0..1, with its label. */
export function Progress({ value, label }: { value: number; label: string }) {
  return (
    <div className="reel-progress" role="progressbar" aria-label={label} aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100}>
      <div style={{ width: `${Math.round(value * 100)}%` }} />
    </div>
  );
}
