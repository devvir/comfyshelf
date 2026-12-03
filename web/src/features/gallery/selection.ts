// Picking filter values like files: click = only this (again: none), Ctrl = toggle, Shift = range from the
// last click, in the order listed. A double click (naming) undoes what its two clicks picked.
import { ui } from '../../store/ui';
import { catOpen } from '../names/aliases';

const anchor: Record<string, string> = {};
const picks: { k: string; before: string[]; t: number }[] = [];

export function setSel(k: string, vals: string[]) {
  const f = { ...ui().f };
  if (vals.length) f[k] = vals.map(String); else delete f[k];
  ui().set({ f });
}

export function clearSel(k: string) { delete anchor[k]; setSel(k, []); }

export function pick(e: { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean; currentTarget: Element }, k: string, v: string) {
  const list = e.currentTarget.closest('[data-list]');
  const order = list ? [...list.querySelectorAll<HTMLElement>('[data-v]')].map(x => x.dataset.v!) : [v];
  const add = e.ctrlKey || e.metaKey, cur = (ui().f[k] || []).map(String);
  let sel = new Set(cur);
  if (e.shiftKey && anchor[k] != null && order.includes(anchor[k])) {
    const a = order.indexOf(anchor[k]), b = order.indexOf(v);
    if (!add) sel = new Set();
    order.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(x => sel.add(x));
  } else if (add) { if (sel.has(v)) sel.delete(v); else sel.add(v); anchor[k] = v; }
  else { sel = sel.size === 1 && sel.has(v) ? new Set() : new Set([v]); anchor[k] = v; }
  picks.push({ k, before: cur, t: performance.now() }); picks.splice(0, picks.length - 2);
  if (v.startsWith('cat:') && sel.has(v)) catOpen.add(v.slice(4));  // a category picked opens, its names ready to narrow it
  setSel(k, [...sel]);
}

/** A double click names a prompt; it doesn't toggle the filter: back to before its clicks. */
export function undoDoubleClick() {
  const recent = picks.filter(p => p.k === 'prompt' && performance.now() - p.t < 700);
  if (recent.length) setSel('prompt', recent[0].before);
  picks.length = 0;
}

export const isOn = (k: string, v: string | number) => (ui().f[k] || []).includes(String(v));
