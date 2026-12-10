// Ctrl+F (Cmd+F): the open tab's own search instead of the browser's. A tab marks its search field with
// data-find="<tab>" (focused and selected), or registers what to do when the field is not on the page (a phone's
// filters behind a button, the canvas's node search). A tab with neither (Start) keeps the browser's.
import { useEffect, useRef } from 'react';
import { ui } from '../../store/ui';

const finders = new Map<string, () => void>();

/** What Ctrl+F does on this tab when its search field is not on the page. */
export function useFind(tab: string, find: () => void) {
  const f = useRef(find);
  f.current = find;
  useEffect(() => {
    const go = () => f.current();
    finders.set(tab, go);
    return () => { if (finders.get(tab) === go) finders.delete(tab); };
  }, [tab]);
}

const field = (tab: string) => [...document.querySelectorAll<HTMLInputElement>(`[data-find="${tab}"]`)].find(e => e.checkVisibility());

/** Focus the tab's search; true when the tab has one (the browser's search then stays closed). */
export function findInTab(): boolean {
  const tab = ui().tab, el = field(tab);
  if (el) { el.focus(); el.select(); return true; }
  const f = finders.get(tab);
  if (!f) return false;
  f();
  requestAnimationFrame(() => requestAnimationFrame(() => { const later = field(tab); if (later) { later.focus(); later.select(); } }));  // a field the finder brought up
  return true;
}
