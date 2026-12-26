// Keeping you in ComfyShelf (a setting, on unless turned off: ui's stay). The browser's Back and Forward move
// between ComfyShelf's tabs (each tab is a step in the browser's history), and never past the first one: the mouse's
// side buttons and Alt+Left/Right go back and forward here, and a sideways swipe does not leave the page.
// Keys: the tabs' are commands (commands.ts, the canvas's own for its workflows). In the installed app, a window of its
// own, the browser lets a page have Ctrl+W, Ctrl+T, Ctrl+N and Ctrl+Tab. The system's keys are never the page's.
import { BAR_TABS, TABS, tabOf } from '../../app/tabs';
import { toolOf, tools } from '../../app/tools';
import { ui, useUi } from '../../store/ui';
import { depth } from '../../lib/back';

export const staying = () => ui().stay !== false;
const installed = () => window.matchMedia('(display-mode: standalone)').matches;

// ---------------------------------------------------------------- the tabs in the browser's history
let step = 0, from = false;  // step: this page's place in its own history (0: the first); from: a move the history made
// where in a tab you are (its place: the Tools tab's tool, Help's page), for the tab that is open
const placeOf = (tab: string) => { const k = tabOf(tab).place; return k && tabOf(tab).id === tab ? k : null; };
const where = () => { const k = placeOf(ui().tab); return k ? { [k]: ui()[k] } : {}; };
const here = () => ({ cs: true, step, tab: ui().tab, ...where(), layers: depth(), top: false });
// the address names the tab (and the place in it), so a reload, a bookmark or a link opens there
const address = () => {
  const k = placeOf(ui().tab), v = k ? ui()[k] : '';
  return `#tab=${ui().tab}${k && v ? `&${k}=${encodeURIComponent(v).replace(/%2F/g, '/')}` : ''}`;
};
/** Opens what the address names, if it names a tab. */
function openAddress() {
  const asked = new URLSearchParams(location.hash.slice(1)), tab = asked.get('tab');
  if (!tab || !TABS.some(t => t.id === tab)) return;
  const k = placeOf(tab), v = k && asked.get(k);
  const page = k === 'tool' && v && tools.all().some(t => t.id === v) ? toolOf(v).page : tab;  // a tool's page (old links say tab=tools for all)
  ui().set({ tab: page, ...(k && v ? { [k]: v } : {}) });
}
openAddress();
history.replaceState({ ...history.state, ...here() }, '', address());
useUi.subscribe((s, was) => {
  const k = placeOf(s.tab);
  if (!staying() || from || (s.tab === was.tab && (!k || s[k] === was[k]))) return;
  step += 1;
  history.pushState(here(), '', address());
});
window.addEventListener('popstate', e => {
  const st = e.state as ({ cs?: boolean; step?: number; tab?: string } & Partial<Record<'tool' | 'doc' | 'gtab' | 'edit', string>>) | null;
  if (!st?.cs) {  // not a step of ours: an address typed in, or a link to one. It opens, and is a step from now on
    step += 1; from = true; openAddress(); from = false;
    history.replaceState(here(), '', address());
    return;
  }
  step = st.step ?? 0;
  from = true;
  const k = placeOf(st.tab ?? ui().tab), v = k ? st[k] : undefined;
  ui().set({ tab: st.tab ?? ui().tab, ...(k && v != null ? { [k]: v } : {}) });
  from = false;
});

/** Back or forward within ComfyShelf: never past its first step. */
export const goBack = () => go(-1), goForward = () => go(1);
function go(dir: -1 | 1) {
  if (dir < 0 && step <= 0) return;
  history.go(dir);
}

// ---------------------------------------------------------------- the mouse's side buttons, swipes
const SIDE: Record<number, -1 | 1> = { 3: -1, 4: 1 };
for (const type of ['mousedown', 'mouseup', 'auxclick'] as const) {
  window.addEventListener(type, e => {
    const dir = SIDE[e.button];
    if (!dir || !staying()) return;
    e.preventDefault();
    if (type === 'mouseup') go(dir);
  }, true);
}
const swipes = () => document.documentElement.classList.toggle('cs-stay', staying());
swipes();
useUi.subscribe((s, was) => { if (s.stay !== was.stay) swipes(); });

// ---------------------------------------------------------------- keys
// the tabs of the bar only (a view opened from an icon, the video editor, is not one of them): Ctrl+Tab and the
// number keys go through what the bar shows, in its order
function tabAt(i: number) {
  const t = BAR_TABS[i];
  if (t) ui().set({ tab: t.id });
}

export function nextTab(dir: 1 | -1) {
  const i = BAR_TABS.findIndex(t => t.id === ui().tab);
  tabAt(i < 0 ? (dir > 0 ? 0 : BAR_TABS.length - 1) : (i + dir + BAR_TABS.length) % BAR_TABS.length);
}

// the installed app's keys that would close or open its window are kept from the browser, whether or not a command has
// them here (Ctrl+W on another tab than the canvas)
window.addEventListener('keydown', e => {
  if (staying() && installed() && (e.ctrlKey || e.metaKey) && !e.altKey && /^(tab|w|t|n)$/i.test(e.key) && (e.key === 'Tab' || !e.shiftKey)) e.preventDefault();
}, true);
