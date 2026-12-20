// A strip with a handle at each end, as a phone's video editor has: drag a handle to choose where the kept part
// starts or ends; the rest is dimmed. A press elsewhere on the strip moves the playhead (onSeek). Positions are
// whole steps from 0 to count - 1 (a video's frames). The strip's background is its children (the frames).
// Handles are sliders: arrow keys move the focused one a step, Shift+arrow ten.
import { useRef, useState } from 'react';
import s from './RangeStrip.module.css';

export type RangeEnd = 'start' | 'end';

export function RangeStrip({ count, value, onChange, at, onSeek, active, onActive, children, label = 'Range' }: {
  count: number; value: [number, number];
  /** a handle moved: the new range, and which end moved (to show that frame) */
  onChange: (v: [number, number], moved: RangeEnd) => void;
  /** the playhead, when known */
  at?: number | null;
  onSeek?: (pos: number) => void;
  /** the handle shown as taken (the one the step buttons move) */
  active?: RangeEnd | null;
  /** a handle was taken (pressed or focused) */
  onActive?: (end: RangeEnd) => void;
  children?: React.ReactNode; label?: string;
}) {
  const track = useRef<HTMLDivElement>(null), [dragging, setDragging] = useState<RangeEnd | 'seek' | null>(null);
  const last = Math.max(1, count - 1), pct = (p: number) => `${(100 * p) / last}%`;
  const posAt = (x: number) => {
    const r = track.current!.getBoundingClientRect();
    return Math.round(Math.min(1, Math.max(0, (x - r.left) / r.width)) * last);
  };
  const move = (end: RangeEnd, p: number) => {
    const [a, b] = value;
    if (end === 'start') { const n = Math.min(p, b); if (n !== a) onChange([n, b], 'start'); }
    else { const n = Math.max(p, a); if (n !== b) onChange([a, n], 'end'); }
  };
  const grab = (what: RangeEnd | 'seek') => (e: React.PointerEvent) => {
    e.preventDefault(); e.stopPropagation();
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    setDragging(what);
    if (what === 'seek') onSeek?.(posAt(e.clientX)); else onActive?.(what);
  };
  const drag = (e: React.PointerEvent) => {
    if (!dragging) return;
    const p = posAt(e.clientX);
    if (dragging === 'seek') onSeek?.(p); else move(dragging, p);
  };
  const drop = () => setDragging(null);
  const keys = (end: RangeEnd) => (e: React.KeyboardEvent) => {
    const by = (e.shiftKey ? 10 : 1) * (e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -1 : e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 1 : 0);
    if (!by) return;
    e.preventDefault(); e.stopPropagation();
    move(end, Math.min(last, Math.max(0, value[end === 'start' ? 0 : 1] + by)));
  };
  const handle = (end: RangeEnd) => {
    const v = value[end === 'start' ? 0 : 1];
    return <div role="slider" tabIndex={0} aria-label={end === 'start' ? `${label} start` : `${label} end`} aria-valuemin={0} aria-valuemax={last}
      aria-valuenow={v} aria-valuetext={`${v + 1} of ${count}`} className={s.handle} data-end={end} data-on={dragging === end || active === end || undefined}
      style={{ left: pct(v) }} onPointerDown={grab(end)} onPointerMove={drag} onPointerUp={drop} onPointerCancel={drop}
      onFocus={() => onActive?.(end)} onKeyDown={keys(end)} />;
  };
  return <div className={s.strip}>
    <div ref={track} className={s.track} onPointerDown={grab('seek')} onPointerMove={drag} onPointerUp={drop} onPointerCancel={drop}>
      <div className={s.back}>{children}</div>
      <div className={s.dim} style={{ left: 0, width: pct(value[0]) }} />
      <div className={s.dim} style={{ left: pct(value[1]), right: 0 }} />
      <div className={s.kept} style={{ left: pct(value[0]), width: `calc(${pct(value[1] - value[0])})` }} />
      {at != null && <div className={s.head} style={{ left: pct(at) }} />}
    </div>
    <div className={s.rail}>{handle('start')}{handle('end')}</div>
  </div>;
}
