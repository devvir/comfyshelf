import { useEffect, useState } from 'react';

/** Text typed in, taken on Enter or when the field is left; Escape puts back what was there. */
export function TextField({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (v: string) => void; placeholder?: string }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const commit = () => { const t = text.trim(); if (!t) return setText(value); if (t !== value) onChange(t); };
  return (
    <input className="reel-text" aria-label={label} value={text} placeholder={placeholder} onChange={(e) => setText(e.target.value)} onBlur={commit}
      onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); if (e.key === 'Escape') { setText(value); } }} />
  );
}
