// A drag handle that resizes a panel: drag, arrow keys (20 px), double-click to reset.
import { useRef } from 'react';
import s from './Resizer.module.css';

interface Props {
  get: () => number; set: (w: number) => void; reset: number;
  sign: 1 | -1;            // +1: dragging right makes it wider; -1: dragging left does
  label: string; className?: string; corner?: boolean;
}

export function Resizer({ get, set, reset, sign, label, className, corner }: Props) {
  const drag = useRef<{ x0: number; w0: number } | null>(null);
  return (
    <div role="separator" aria-label={label} tabIndex={0} title="Drag to resize, double-click to reset"
      className={`${corner ? s.corner : s.bar} ${className || ''}`}
      onPointerDown={e => {
        if (e.button !== 0) return;
        e.preventDefault();
        e.currentTarget.setPointerCapture(e.pointerId);
        drag.current = { x0: e.clientX, w0: get() };
        e.currentTarget.dataset.drag = '1';
      }}
      onPointerMove={e => { if (drag.current) set(drag.current.w0 + sign * (e.clientX - drag.current.x0)); }}
      onPointerUp={e => { drag.current = null; delete e.currentTarget.dataset.drag; }}
      onPointerCancel={e => { drag.current = null; delete e.currentTarget.dataset.drag; }}
      onDoubleClick={() => set(reset)}
      onKeyDown={e => {
        if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
        e.preventDefault(); e.stopPropagation();
        set(get() + sign * (e.key === 'ArrowRight' ? 20 : -20));
      }} />
  );
}

export const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, Math.round(v)));
