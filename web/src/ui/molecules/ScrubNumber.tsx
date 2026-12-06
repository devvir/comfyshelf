// A number as ComfyUI draws it on a node: − value +. Drag across the value to change it (a step per 10 pixels);
// click it, or Tab into it, to type, which selects the number. A typed sum is worked out ("512*2"). Enter or leaving the field
// keeps it, Esc goes back; ↑ ↓ step it, Page Up and Page Down by ten steps. The field is the browser's own while
// typing: React never rewrites its text, so its undo is a field's undo.
import { useLayoutEffect, useRef, useState } from 'react';
import { evaluate } from './math';
import s from './ScrubNumber.module.css';

export interface ScrubNumberProps {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min?: number;
  max?: number;
  step?: number;
  int?: boolean;
  className?: string;
}

const places = (x: number) => { const t = String(x); return t.includes('e-') ? Number(t.split('e-')[1]) : t.includes('.') ? t.split('.')[1].length : 0; };

export function ScrubNumber({ label, value, onChange, min = -Infinity, max = Infinity, step = 1, int, className }: ScrubNumberProps) {
  const field = useRef<HTMLInputElement>(null), latest = useRef(value);
  latest.current = value;
  const [typing, setTyping] = useState(false);
  const fit = (v: number) => Math.min(max, Math.max(min, int ? Math.round(v) : v));
  const by = (n: number) => { const v = latest.current; onChange(fit(Number((v + n * step).toFixed(Math.max(places(step), places(v)))))); };
  useLayoutEffect(() => {  // not typing: the field shows the value
    const el = field.current;
    if (el && !typing && el.value !== String(value)) el.value = String(value);
  });
  const keep = () => {
    const el = field.current;
    if (!el) return;
    const v = evaluate(el.value);
    if (v === undefined) el.value = String(latest.current); else if (fit(v) !== latest.current) onChange(fit(v)); else el.value = String(latest.current);
    setTyping(false);
  };
  // dragging across the value; a press that does not move is a click: typing
  const drag = useRef<{ x: number; done: number; moved: boolean } | null>(null);
  return <div className={`${s.box} ${className ?? ''}`}>
    <button type="button" tabIndex={-1} className={s.step} aria-label={`Less ${label}`} disabled={value <= min} onClick={() => by(-1)}>−</button>
    <div className={s.value}>
      <input ref={field} className={s.input} aria-label={label} inputMode={int ? 'numeric' : 'decimal'} autoComplete="off" spellCheck={false}
        onFocus={e => { if (!typing) { setTyping(true); e.currentTarget.select(); } }}  /* Tab into it: typing, the number selected */
        onBlur={keep}
        onKeyDown={e => {
          if (e.key === 'Enter') { e.preventDefault(); keep(); field.current?.blur(); }
          else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); if (field.current) field.current.value = String(latest.current); setTyping(false); field.current?.blur(); }
          else if (e.key === 'ArrowUp' || e.key === 'ArrowDown' || e.key === 'PageUp' || e.key === 'PageDown') {
            e.preventDefault();
            const typed = evaluate(field.current?.value ?? '');
            if (typed !== undefined && typed !== latest.current) latest.current = fit(typed);
            by((e.key === 'ArrowUp' || e.key === 'PageUp' ? 1 : -1) * (e.key.startsWith('Page') ? 10 : 1));
            requestAnimationFrame(() => { const el = field.current; if (el) { el.value = String(latest.current); el.select(); } });
          }
        }} />
      {!typing && <div className={s.scrub} role="presentation"
        onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); drag.current = { x: e.clientX, done: 0, moved: false }; }}
        onPointerMove={e => {
          const d = drag.current;
          if (!d) return;
          const dx = e.clientX - d.x;
          if (Math.abs(dx) > 2) d.moved = true;
          const n = Math.trunc((dx - d.done) / 10);
          if (n) { d.done += n * 10; by(n); }
        }}
        onPointerUp={() => {
          const d = drag.current;
          drag.current = null;
          if (d && !d.moved) field.current?.focus();  // typing, the number selected (onFocus)
        }} />}
    </div>
    <button type="button" tabIndex={-1} className={s.step} aria-label={`More ${label}`} disabled={value >= max} onClick={() => by(1)}>+</button>
  </div>;
}
