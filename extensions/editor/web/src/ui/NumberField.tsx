import { useEffect, useState } from 'react';

/**
 * A number typed in. It behaves as any field on the web; the value is taken when the person presses Enter or leaves
 * the field, and one out of range is brought back into it.
 */
export function NumberField({ label, tip, value, onChange, min, max, step, suffix, width = 72 }: {
  label: string; tip?: string; value: number; onChange: (v: number) => void; min?: number; max?: number; step?: number; suffix?: string; width?: number;
}) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const commit = () => {
    const n = Number(text.replace(',', '.'));
    if (!Number.isFinite(n) || text.trim() === '') return setText(String(value));
    const v = Math.min(max ?? Infinity, Math.max(min ?? -Infinity, n));
    setText(String(v));
    if (v !== value) onChange(v);
  };
  return (
    <label className="reel-field" data-tip={tip}>
      <span>{label}</span>
      <span className="reel-input">
        <input inputMode="decimal" value={text} style={{ width }} step={step} onChange={(e) => setText(e.target.value)} onBlur={commit}
          onKeyDown={(e) => { if (e.key === 'Enter') commit(); if (e.key === 'Escape') setText(String(value)); }} />
        {suffix && <em>{suffix}</em>}
      </span>
    </label>
  );
}
