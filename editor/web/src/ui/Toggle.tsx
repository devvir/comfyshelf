/** An on-off switch with its label; `tip` says what it does and what to weigh. */
export function Toggle({ label, tip, value, onChange, disabled }: { label: string; tip?: string; value: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className="reel-toggle" data-tip={tip}>
      <input type="checkbox" role="switch" checked={value} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span className="reel-track" aria-hidden="true" />
      <span>{label}</span>
    </label>
  );
}
