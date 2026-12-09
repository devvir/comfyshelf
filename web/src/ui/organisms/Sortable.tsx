// A list put in order by dragging: each row has a handle (SortHandle). Drag it with the mouse or a finger and a line
// shows where the row would go; nothing moves until it is let go. With the handle focused, the arrow keys move the
// row one place. Rows are marked with sortRow(id); the list is told once, with the new order.
import { useRef, useState } from 'react';
import { Icon } from '../atoms';
import s from './Sortable.module.css';

export interface Sorting {
  /** What a row needs: spread on it. */
  row: (id: string) => Record<string, unknown>;
  /** What its handle needs: spread on a SortHandle. */
  handle: (id: string, label: string) => SortHandleProps;
}
export interface SortHandleProps { label: string; onPointerDown: (e: React.PointerEvent) => void; onKeyDown: (e: React.KeyboardEvent) => void }

export function useSortable(ids: string[], onOrder: (ids: string[]) => void): Sorting {
  const [drag, setDrag] = useState<{ id: string; over: string | null; after: boolean } | null>(null);
  const live = useRef(drag);
  live.current = drag;
  const moved = (id: string, to: string, after: boolean) => {
    const rest = ids.filter(x => x !== id), at = rest.indexOf(to);
    return at < 0 || id === to ? ids : [...rest.slice(0, at + (after ? 1 : 0)), id, ...rest.slice(at + (after ? 1 : 0))];
  };
  const start = (id: string, e: React.PointerEvent) => {
    if (e.button > 0) return;
    e.preventDefault();
    const el = e.currentTarget as HTMLElement;
    el.setPointerCapture(e.pointerId);
    setDrag({ id, over: null, after: false });
    const move = (m: PointerEvent) => {
      const row = (document.elementFromPoint(m.clientX, m.clientY) as Element | null)?.closest<HTMLElement>('[data-sort-id]');
      if (!row) return;
      const r = row.getBoundingClientRect();
      setDrag({ id, over: row.dataset.sortId!, after: m.clientY > r.top + r.height / 2 });
    };
    const end = (m: PointerEvent) => {
      el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', end); el.removeEventListener('pointercancel', end);
      const d = live.current;
      setDrag(null);
      if (m.type === 'pointerup' && d?.over) { const next = moved(id, d.over, d.after); if (next.join() !== ids.join()) onOrder(next); }
    };
    el.addEventListener('pointermove', move); el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
  };
  const key = (id: string, e: React.KeyboardEvent) => {
    const by = e.key === 'ArrowUp' ? -1 : e.key === 'ArrowDown' ? 1 : 0, at = ids.indexOf(id), to = at + by;
    if (!by || to < 0 || to >= ids.length) return;
    e.preventDefault();
    const next = [...ids];
    [next[at], next[to]] = [next[to], next[at]];
    onOrder(next);
  };
  return {
    row: id => ({ 'data-sort-id': id, 'data-sorting': drag?.id === id || undefined,
      'data-drop': drag && drag.over === id && drag.id !== id ? (drag.after ? 'after' : 'before') : undefined, className: s.row }),
    handle: (id, label) => ({ label, onPointerDown: e => start(id, e), onKeyDown: e => key(id, e) }),
  };
}

/** The grip a row is dragged by. Its label says what it moves ("Move Tags"). */
export function SortHandle({ label, ...p }: SortHandleProps) {
  return <button type="button" className={s.handle} aria-label={label} title="Drag to reorder" {...p}><Icon name="grip" size={14} /></button>;
}
