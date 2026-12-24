import { useEffect, useRef, useState } from 'react';

/** A colour (#rrggbb) from the browser's picker. The field follows the picker as it moves; the colour is taken when
 * the picker closes, so one choice is one change. */
export function ColorField({ label, tip, value, onChange }: { label: string; tip?: string; value: string; onChange: (v: string) => void }) {
  const [shown, setShown] = useState(value);
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => setShown(value), [value]);
  useEffect(() => {
    const input = ref.current;
    if (!input) return;
    const taken = () => { if (input.value !== value) onChange(input.value); };
    input.addEventListener('change', taken);  // the browser's own change: when the picker closes, not on every move
    return () => input.removeEventListener('change', taken);
  }, [value, onChange]);
  return (
    <label className="reel-field" data-tip={tip}>
      <span>{label}</span>
      <input ref={ref} type="color" className="reel-color" value={shown} onChange={(e) => setShown(e.target.value)} />
    </label>
  );
}
