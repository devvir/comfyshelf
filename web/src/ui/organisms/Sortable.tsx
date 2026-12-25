// A list put in order by dragging: each row has a handle (SortHandle). Drag it with the mouse or a finger and a line
// shows where the row would go; nothing moves until it is let go. With the handle focused, the arrow keys move the
// row one place, and Esc or letting go off the list leaves it where it was. Rows are drawn in sort.ids and marked
// with sort.row(id); the list is told once, with the new order, which shows at once. axis 'x': a row of things put
// in order left to right (columns): the line is at their side, and Left and Right move one. Held near the edge of
// the list's scroll area, or past it, the area scrolls (faster the further out), so rows out of view can be reached.
// A save that fails (onOrder throws) puts the rows back.
//
// Things too small for a handle (tabs) are dragged by themselves: spread sort.grab(id) on one. With the mouse it is
// pressed and moved; a finger is held on it first (until then it scrolls the strip), and lifting that finger without
// having moved is the long press it is everywhere: its menu.
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { PRESS_MS, SLACK, liftIsNothing } from '../../lib/press';
import { Icon } from '../atoms';
import s from './Sortable.module.css';

export interface Sorting {
  /** The order to draw the rows in: the one given, or the one just made here while it is being saved. */
  ids: string[];
  /** What a row needs: spread on it. */
  row: (id: string) => Record<string, unknown>;
  /** What its handle needs: spread on a SortHandle. */
  handle: (id: string, label: string) => SortHandleProps;
  /** Dragged by itself, without a handle: spread on the row too. */
  grab: (id: string) => { onPointerDown: (e: React.PointerEvent) => void; 'data-press': 'own' };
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
  const start = (id: string, el: HTMLElement, e: { pointerId: number; clientX: number; clientY: number }) => {
    el.setPointerCapture(e.pointerId);
    setDrag({ id, over: null, after: false });
    const area = scroller(el, axis);
    let at = { x: e.clientX, y: e.clientY }, frame = 0;
    const aim = (scrolling: boolean) => {
      const p = inside(area, axis, at);  // past an edge of the area: the row at that edge
      const row = (document.elementFromPoint(p.x, p.y) as Element | null)?.closest<HTMLElement>('[data-sort-id]');
      if (!row) {  // off the list: letting go there changes nothing; past an edge that scrolls, the aim stays
        if (!scrolling) setDrag({ id, over: null, after: false });
        return;
      }
      const r = row.getBoundingClientRect();
      setDrag({ id, over: row.dataset.sortId!, after: axis === 'x' ? p.x > r.left + r.width / 2 : p.y > r.top + r.height / 2 });
    };
    const tick = () => {  // the area scrolled while the pointer is held at its edge, moving or not
      const by = speed(area, axis, at);
      if (by) {
        const before = axis === 'x' ? area.scrollLeft : area.scrollTop;
        area.scrollBy(axis === 'x' ? { left: by } : { top: by });
        if ((axis === 'x' ? area.scrollLeft : area.scrollTop) !== before) aim(true);
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    const move = (m: PointerEvent) => { at = { x: m.clientX, y: m.clientY }; aim(speed(area, axis, at) !== 0); };
    const stop = () => {
      cancelAnimationFrame(frame);
      for (const [k, f] of [['pointermove', move], ['pointerup', end], ['pointercancel', end], ['lostpointercapture', end]] as const) el.removeEventListener(k, f as EventListener);
      window.removeEventListener('keydown', esc, true);
      setDrag(null);
    };
    const end = (m: PointerEvent) => {
      if (m.type === 'lostpointercapture' && m.target !== el) return;  // a finger first belongs to what it touched (the grip's icon, the tab's name): el took it over
      const d = live.current;
      stop();
      if (m.type === 'pointerup' && d?.over) order(moved(id, d.over, d.after));
    };
    const esc = (k: KeyboardEvent) => { if (k.key === 'Escape') { k.preventDefault(); k.stopPropagation(); stop(); } };
    el.addEventListener('pointermove', move); el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end); el.addEventListener('lostpointercapture', end);
    window.addEventListener('keydown', esc, true);
  };
  // a finger held on a row (grab): from then on it drags, and the browser must not scroll with it. The listener has to
  // be there before the finger comes down for the browser to ask it.
  const lifted = useRef(false);
  useEffect(() => {
    const no = (e: TouchEvent) => { if (lifted.current && e.cancelable) e.preventDefault(); };
    window.addEventListener('touchmove', no, { passive: false });
    return () => window.removeEventListener('touchmove', no);
  }, []);
  const grab = (id: string, e: React.PointerEvent) => {
    if (e.button > 0 || !e.isPrimary || (e.target as Element).closest('button, input')) return;
    const el = e.currentTarget as HTMLElement, on = e.target as Element, touch = e.pointerType !== 'mouse';
    const from = { pointerId: e.pointerId, clientX: e.clientX, clientY: e.clientY };
    let held = false, moving = false;
    const timer = touch ? window.setTimeout(() => { held = lifted.current = true; setDrag({ id, over: null, after: false }); }, PRESS_MS) : 0;
    const move = (m: PointerEvent) => {
      if (m.pointerId !== from.pointerId || moving || Math.hypot(m.clientX - from.clientX, m.clientY - from.clientY) <= (touch ? SLACK : 4)) return;
      if (touch && !held) { done(); return; }  // a finger that moves at once scrolls
      moving = true;
      start(id, el, { ...from, clientX: m.clientX, clientY: m.clientY });
    };
    const up = (m: PointerEvent) => {
      if (m.pointerId !== from.pointerId) return;
      const press = held && !moving && m.type === 'pointerup';
      if (held && !moving) setDrag(null);
      if (held || moving) liftIsNothing();
      done();
      if (press && on.isConnected) on.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: from.clientX, clientY: from.clientY, button: 2 }));
    };
    const menu = (m: MouseEvent) => { if (touch && m.isTrusted) { m.preventDefault(); m.stopPropagation(); } };  // the phone's own, while the finger is still down
    const done = () => {
      window.clearTimeout(timer);
      lifted.current = false;
      window.removeEventListener('pointermove', move); window.removeEventListener('contextmenu', menu, true);
      window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up);
    };
    window.addEventListener('pointermove', move); window.addEventListener('contextmenu', menu, true);
    window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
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
    handle: (id, label) => ({ label, onKeyDown: e => key(id, e),
      onPointerDown: e => { if (e.button > 0) return; e.preventDefault(); start(id, e.currentTarget as HTMLElement, e); } }),
    grab: id => ({ onPointerDown: e => grab(id, e), 'data-press': 'own' }),
  };
}

/** What a drag scrolls: the nearest ancestor that scrolls along the axis, else the page. */
function scroller(el: HTMLElement, axis: 'x' | 'y'): HTMLElement {
  for (let p = el.parentElement; p; p = p.parentElement) {
    const o = getComputedStyle(p)[axis === 'x' ? 'overflowX' : 'overflowY'];
    if ((o === 'auto' || o === 'scroll') && (axis === 'x' ? p.scrollWidth > p.clientWidth : p.scrollHeight > p.clientHeight)) return p;
  }
  return (document.scrollingElement as HTMLElement) ?? document.documentElement;
}

/** The part of the area the rows show in: its box, less the bars stuck at its top and bottom (a toolbar that stays
 *  while the rest scrolls), so the edges that scroll are where the rows meet them. */
function bounds(area: HTMLElement) {
  const page = area === document.scrollingElement || area === document.documentElement;
  const r = page ? { top: 0, left: 0, bottom: innerHeight, right: innerWidth } : area.getBoundingClientRect();
  let { top, bottom } = r;
  for (const c of Array.from((page ? document.body : area).children)) {
    const st = getComputedStyle(c);
    if (st.position !== 'sticky' && st.position !== 'fixed' || st.pointerEvents === 'none') continue;
    const b = c.getBoundingClientRect();
    if (!b.height || b.height > (r.bottom - r.top) / 2) continue;
    if (st.top !== 'auto' && b.top <= r.top + 1) top = Math.max(top, b.bottom);
    else if (st.bottom !== 'auto' && b.bottom >= r.bottom - 1) bottom = Math.min(bottom, b.top);
  }
  return { top, bottom, left: r.left, right: r.right };
}

/** The point, brought back inside the area along the axis. */
function inside(area: HTMLElement, axis: 'x' | 'y', at: { x: number; y: number }) {
  const r = bounds(area), [lo, hi] = axis === 'x' ? [r.left + 1, r.right - 2] : [r.top + 1, r.bottom - 2];
  const v = Math.min(hi, Math.max(lo, axis === 'x' ? at.x : at.y));
  return axis === 'x' ? { x: v, y: at.y } : { x: at.x, y: v };
}

/** Pixels to scroll this frame: none away from the edges; within EDGE of one, up to 16; past it, more the further
 *  out, up to 64. */
const EDGE = 56;
function speed(area: HTMLElement, axis: 'x' | 'y', at: { x: number; y: number }): number {
  const r = bounds(area);
  const [lo, hi, v] = axis === 'x' ? [r.left, r.right, at.x] : [r.top, r.bottom, at.y];
  const edge = Math.min(EDGE, (hi - lo) / 4);
  const pull = v < lo + edge ? -(lo + edge - v) : v > hi - edge ? v - (hi - edge) : 0;
  if (!pull) return 0;
  const n = Math.abs(pull), px = n <= edge ? 16 * n / edge : Math.min(64, 16 + (n - edge) / 2);
  return Math.sign(pull) * Math.max(1, Math.round(px));
}

/** The grip a row is dragged by. Its label says what it moves ("Move Tags"). */
export function SortHandle({ label, ...p }: SortHandleProps) {
  return <button type="button" className={s.handle} data-sort-handle aria-label={label} title="Drag to reorder" {...p}><Icon name="grip" size={14} /></button>;
}
