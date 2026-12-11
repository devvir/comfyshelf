// Picking filter values like files: click = only this (again: none), Ctrl = toggle, Shift = range from the
// last click, in the order listed. On a touch screen (no Ctrl) a tap toggles.
import { ui } from '../../store/ui';
import { catOpen } from '../names/aliases';
import { isTouch } from '../../ui';

const anchor: Record<string, string> = {};

export function setSel(k: string, vals: string[]) {
  const f = { ...ui().f };
  if (vals.length) f[k] = vals.map(String); else delete f[k];
  ui().set({ f });
}

export function clearSel(k: string) { delete anchor[k]; setSel(k, []); }

export function pick(e: { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean; currentTarget: Element }, k: string, v: string) {
  const list = e.currentTarget.closest('[data-list]');
  const order = list ? [...list.querySelectorAll<HTMLElement>('[data-v]')].map(x => x.dataset.v!) : [v];
  const add = e.ctrlKey || e.metaKey || isTouch(), cur = (ui().f[k] || []).map(String);
  let sel = new Set(cur);
  if (e.shiftKey && anchor[k] != null && order.includes(anchor[k])) {
    const a = order.indexOf(anchor[k]), b = order.indexOf(v);
    if (!add) sel = new Set();
    order.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(x => sel.add(x));
  } else if (add) { if (sel.has(v)) sel.delete(v); else sel.add(v); anchor[k] = v; }
  else { sel = sel.size === 1 && sel.has(v) ? new Set() : new Set([v]); anchor[k] = v; }
  if (v.startsWith('cat:') && sel.has(v)) catOpen.add(v.slice(4));  // a category picked opens, its names ready to narrow it
  setSel(k, [...sel]);
}

export const isOn = (k: string, v: string | number) => (ui().f[k] || []).includes(String(v));
