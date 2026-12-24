import { useEffect, useState } from 'react';

/** A setting with a range: a slider and the exact number beside it. The value is sent when the slider is let go. */
export function Slider({ label, tip, value, min, max, step, onChange }: {
  label: string; tip?: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void;
}) {
  const [v, setV] = useState(value);
  useEffect(() => setV(value), [value]);
  const send = () => { if (v !== value) onChange(v); };
  return (
    <label className="reel-slider" data-tip={tip}>
      <span>{label}</span>
      <input type="range" min={min} max={max} step={step} value={v} onChange={(e) => setV(Number(e.target.value))} onPointerUp={send} onKeyUp={send} onBlur={send} />
      <output>{Number(v.toFixed(3))}</output>
    </label>
  );
}
