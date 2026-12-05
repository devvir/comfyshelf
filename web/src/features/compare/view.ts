// One zoom and pan shared by every pane of a comparison: wheel or pinch zooms at the pointer, a drag pans, a
// double-click resets; each pane applies the same transform, so the images move together.
import { useCallback, useRef, useState } from 'react';

export interface View { s: number; x: number; y: number }
export const FIT: View = { s: 1, x: 0, y: 0 };
const MAX = 16;

export interface SharedView {
  view: View;
  reset: () => void;
  zoom: (by: number) => void;
  /** Props for a pane: it zooms and pans the shared view. */
  bind: {
    onWheel: (e: React.WheelEvent<HTMLElement>) => void;
    onPointerDown: (e: React.PointerEvent<HTMLElement>) => void;
    onDoubleClick: () => void;
  };
  /** The transform for what a pane shows (origin: its top left). */
  style: React.CSSProperties;
}

export function useSharedView(): SharedView {
  const [view, setView] = useState<View>(FIT);
  const box = useRef<DOMRect | null>(null);
  const at = useCallback((v: View, by: number, cx: number, cy: number): View => {
    const s = Math.min(MAX, Math.max(1, v.s * by));
    if (s === 1) return FIT;
    return { s, x: cx - (cx - v.x) * (s / v.s), y: cy - (cy - v.y) * (s / v.s) };
  }, []);
  const onWheel = (e: React.WheelEvent<HTMLElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const by = Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015));
    setView(v => at(v, by, e.clientX - r.left, e.clientY - r.top));
  };
  const onPointerDown = (e: React.PointerEvent<HTMLElement>) => {
    if (e.button !== 0 || (e.target as Element).closest('[data-handle]')) return;
    box.current = e.currentTarget.getBoundingClientRect();
    const start = { x: e.clientX, y: e.clientY };
    let last = start;
    const move = (m: PointerEvent) => { const dx = m.clientX - last.x, dy = m.clientY - last.y; last = { x: m.clientX, y: m.clientY };
      setView(v => v.s === 1 ? v : { ...v, x: v.x + dx, y: v.y + dy }); };
    const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  };
  const zoom = (by: number) => setView(v => { const r = box.current; return at(v, by, (r?.width ?? 800) / 2, (r?.height ?? 600) / 2); });
  return {
    view, reset: () => setView(FIT), zoom,
    bind: { onWheel, onPointerDown, onDoubleClick: () => setView(FIT) },
    style: { transform: `translate(${view.x}px, ${view.y}px) scale(${view.s})`, transformOrigin: '0 0' },
  };
}
