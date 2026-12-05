// A drag handle that resizes a panel: drag, arrow keys (20 px), double-click to reset. Across (the default)
// it is a thin bar between columns; down (axis y) a wider bar with a grip between rows, for a thumb.
import { useRef } from 'react';
import s from './Resizer.module.css';

interface Props {
  get: () => number; set: (w: number) => void; reset: number;
  sign: 1 | -1;            // +1: dragging right makes it wider; -1: dragging left does
  label: string; className?: string; corner?: boolean;
  axis?: 'x' | 'y';        // y: between rows; sign +1: dragging down makes it taller
}

export function Resizer({ get, set, reset, sign, label, className, corner, axis = 'x' }: Props) {
  const at = (e: { clientX: number; clientY: number }) => axis === 'y' ? e.clientY : e.clientX;
  const [less, more] = axis === 'y' ? ['ArrowUp', 'ArrowDown'] : ['ArrowLeft', 'ArrowRight'];
  const drag = useRef<{ x0: number; w0: number } | null>(null);
  return (
    <div role="separator" aria-label={label} tabIndex={0} title="Drag to resize, double-click to reset"
      className={`${corner ? s.corner : axis === 'y' ? s.row : s.bar} ${className || ''}`}
      onPointerDown={e => {
        if (e.button !== 0) return;
        e.preventDefault();
        e.currentTarget.setPointerCapture(e.pointerId);
        drag.current = { x0: at(e), w0: get() };
        e.currentTarget.dataset.drag = '1';
      }}
      onPointerMove={e => { if (drag.current) set(drag.current.w0 + sign * (at(e) - drag.current.x0)); }}
      onPointerUp={e => { drag.current = null; delete e.currentTarget.dataset.drag; }}
      onPointerCancel={e => { drag.current = null; delete e.currentTarget.dataset.drag; }}
      onDoubleClick={() => set(reset)}
      onKeyDown={e => {
        if (e.key !== less && e.key !== more) return;
        e.preventDefault(); e.stopPropagation();
        set(get() + sign * (e.key === more ? 20 : -20));
      }} />
  );
}

export const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, Math.round(v)));
