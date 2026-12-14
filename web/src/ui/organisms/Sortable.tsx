// A list put in order by dragging: each row has a handle (SortHandle). Drag it with the mouse or a finger and a line
// shows where the row would go; nothing moves until it is let go. With the handle focused, the arrow keys move the
// row one place, and Esc or letting go off the list leaves it where it was. Rows are drawn in sort.ids and marked
// with sort.row(id); the list is told once, with the new order, which shows at once. axis 'x': a row of things put
// in order left to right (columns): the line is at their side, and Left and Right move one.
// A save that fails (onOrder throws) puts the rows back.
import { useLayoutEffect, useRef, useState } from 'react';
import { Icon } from '../atoms';
import s from './Sortable.module.css';

export interface Sorting {
  /** The order to draw the rows in: the one given, or the one just made here while it is being saved. */
  ids: string[];
  /** What a row needs: spread on it. */
  row: (id: string) => Record<string, unknown>;
  /** What its handle needs: spread on a SortHandle. */
  handle: (id: string, label: string) => SortHandleProps;
}
export interface SortHandleProps { label: string; onPointerDown: (e: React.PointerEvent) => void; onKeyDown: (e: React.KeyboardEvent) => void }

export function useSortable(given: string[], onOrder: (ids: string[]) => void | Promise<void>, axis: 'x' | 'y' = 'y'): Sorting {
  const [drag, setDrag] = useState<{ id: string; over: string | null; after: boolean } | null>(null);
  // the order as just changed here: shown at once, while it is being saved and until the list given moves on
  const [mine, setMine] = useState<{ ids: string[]; from: string | null } | null>(null);  // from null: still saving
  const ids = mine && (mine.from === null || mine.from === given.join()) ? mine.ids : given;
  const now = useRef(given);
  now.current = given;
  // saves go one at a time and only the newest waits: two quick moves cannot reach the server out of order
  const saving = useRef(false), wanted = useRef<string[] | null>(null);
  const send = async () => {
    if (saving.current) return;
    saving.current = true;
    let last: string[] | null = null, failed = false;
    while (wanted.current && !failed) {
      last = wanted.current; wanted.current = null;
      try { await onOrder(last); } catch { failed = true; wanted.current = null; }
    }
    saving.current = false;
    setMine(failed ? null : m => m && { ...m, from: now.current.join() });  // not saved: back to the order given
  };
  const focus = useRef<string | null>(null);
  const live = useRef(drag);
  live.current = drag;
  useLayoutEffect(() => {  // a row moved with the keys keeps its handle focused (the browser drops focus from a moved
    // node), before the next key can arrive
    if (!focus.current) return;
    document.querySelector<HTMLElement>(`[data-sort-id="${CSS.escape(focus.current)}"] [data-sort-handle]`)?.focus();
    focus.current = null;
  });
  const order = (next: string[]) => {
    if (next.join() === ids.join()) return;
    setMine({ ids: next, from: null });
    wanted.current = next;
    void send();
  };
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
      if (!row) return setDrag({ id, over: null, after: false });  // off the list: letting go there changes nothing
      row.scrollIntoView({ block: 'nearest', inline: 'nearest' });  // a row half out of view comes in: the list follows the drag
      const r = row.getBoundingClientRect();
      setDrag({ id, over: row.dataset.sortId!, after: axis === 'x' ? m.clientX > r.left + r.width / 2 : m.clientY > r.top + r.height / 2 });
    };
    const stop = () => {
      for (const [k, f] of [['pointermove', move], ['pointerup', end], ['pointercancel', end], ['lostpointercapture', end]] as const) el.removeEventListener(k, f as EventListener);
      window.removeEventListener('keydown', esc, true);
      setDrag(null);
    };
    const end = (m: PointerEvent) => {
      const d = live.current;
      stop();
      if (m.type === 'pointerup' && d?.over) order(moved(id, d.over, d.after));
    };
    const esc = (k: KeyboardEvent) => { if (k.key === 'Escape') { k.preventDefault(); k.stopPropagation(); stop(); } };
    el.addEventListener('pointermove', move); el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end); el.addEventListener('lostpointercapture', end);
    window.addEventListener('keydown', esc, true);
  };
  const key = (id: string, e: React.KeyboardEvent) => {
    const [less, more] = axis === 'x' ? ['ArrowLeft', 'ArrowRight'] : ['ArrowUp', 'ArrowDown'];
    const by = e.key === less ? -1 : e.key === more ? 1 : 0, at = ids.indexOf(id), to = at + by;
    if (!by || to < 0 || to >= ids.length) return;
    e.preventDefault();
    const next = [...ids];
    [next[at], next[to]] = [next[to], next[at]];
    focus.current = id;
    order(next);
  };
  return {
    ids,
    row: id => ({ 'data-sort-id': id, 'data-sorting': drag?.id === id || undefined, 'data-axis': axis,
      'data-drop': drag && drag.over === id && drag.id !== id ? (drag.after ? 'after' : 'before') : undefined, className: s.row }),
    handle: (id, label) => ({ label, onPointerDown: e => start(id, e), onKeyDown: e => key(id, e) }),
  };
}

/** The grip a row is dragged by. Its label says what it moves ("Move Tags"). */
export function SortHandle({ label, ...p }: SortHandleProps) {
  return <button type="button" className={s.handle} data-sort-handle aria-label={label} title="Drag to reorder" {...p}><Icon name="grip" size={14} /></button>;
}
