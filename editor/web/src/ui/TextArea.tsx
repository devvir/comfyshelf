import { useEffect, useState } from 'react';

/** Lines of text typed in, taken when the field is left. Enter starts a new line; Escape puts back what was there. */
export function TextArea({ label, tip, value, onChange }: { label: string; tip?: string; value: string; onChange: (v: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  return (
    <label className="reel-field reel-field-tall" data-tip={tip}>
      <span>{label}</span>
      <textarea className="reel-text" rows={Math.min(6, Math.max(2, text.split('\n').length))} value={text}
        onChange={(e) => setText(e.target.value)} onBlur={() => { if (text !== value) onChange(text); }}
        onKeyDown={(e) => { if (e.key === 'Escape') setText(value); }} />
    </label>
  );
}
