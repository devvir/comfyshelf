// The browser's Back (a phone's back button or gesture) closes what was opened last: a window, a sheet, the side
// panel, a full-screen view. Each of them is a step in the browser's history while it is open, so Back undoes the
// steps in the order they were made, down to the tabs (features/shell/stay.ts keeps those), instead of leaving the
// page with things still open.
//
// One hook, for anything that opens over the page: useBackCloses(open, close). Windows, sheets and drawers get it
// from the shared components (ui's useOverlay); nothing else has to know about the history.
import { useEffect, useRef } from 'react';

type Layer = { close: () => void };
const layers: Layer[] = [];  // what is open, in the order it opened
let ours = 0;                // history moves this file asked for: their popstate is not the user's Back
let later: number[] = [];    // steps to add once those moves are over (history.back() takes effect later: a step added
                             // before it would be the one it takes out)

/** How many layers are open: kept in each history step (shell/stay.ts adds it to its own). */
export const depth = () => layers.length;

type Step = { layers?: number; top?: boolean } | null;  // top: the step was made for a layer (not for a tab)
const mine = (n: number) => { const st = history.state as Step; return !!st?.top && st.layers === n; };

const step = (n: number) => history.pushState({ ...history.state, layers: n, top: true }, '');

function opened(layer: Layer) {
  layers.push(layer);
  if (ours > 0) { later.push(layers.length); return; }
  if (mine(layers.length)) return;  // Back led to this layer's own step and the page opened it again (a tab's side panel): that step is its step
  step(layers.length);
}

/** Closed from the page (its own button, Esc, a click outside): its step is taken back out of the history, when it
 * is still the last one (something else may have been stepped to since: then the step stays, and does nothing). */
function closed(layer: Layer) {
  const at = layers.indexOf(layer);
  if (at < 0) return;  // Back closed it: its step is gone already
  layers.splice(at, 1);
  const unmade = later.includes(at + 1);  // its step was not added yet: it never will be
  later = later.filter(n => n <= layers.length);
  if (!unmade && mine(at + 1)) { ours++; history.back(); }
}

window.addEventListener('popstate', e => {
  if (ours > 0) {
    if (--ours === 0) { const n = later; later = []; for (const k of n) if (k <= layers.length) step(k); }  // the steps put off meanwhile
    return;
  }
  const want = (e.state as Step)?.layers ?? 0;
  while (layers.length > want) layers.pop()!.close();  // Back: the last opened closes first
});

/** While open is true, Back calls close (which must make open false). */
export function useBackCloses(open: boolean, close: () => void): void {
  const latest = useRef(close);
  latest.current = close;
  useEffect(() => {
    if (!open) return;
    const layer: Layer = { close: () => latest.current() };
    opened(layer);
    return () => closed(layer);
  }, [open]);
}
