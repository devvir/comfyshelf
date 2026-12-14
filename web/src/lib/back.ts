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
let moving: number[] = [];   // history moves this file asked for, in steps, not done yet: their popstate is not the
                             // user's Back (history.go() takes effect later, and history.state does not show it until then)
let queued = 0;              // steps to take back, not asked yet: the layers closed together go back in one move
let later: number[] = [];    // steps to add once those moves are over (a step added before them would be one they
                             // take out)

/** How many layers are open: kept in each history step (shell/stay.ts adds it to its own). */
export const depth = () => layers.length;

type Step = { layers?: number; top?: boolean } | null;  // top: the step was made for a layer (not for a tab)
const mine = (n: number) => { const st = history.state as Step; return !!st?.top && st.layers === n; };

const step = (n: number) => history.pushState({ ...history.state, layers: n, top: true }, '');

const busy = () => moving.length > 0 || queued > 0;

/** n more steps back, with any other layer closed in the same moment: one move. */
function takeBack(n: number) {
  queued += n;
  if (queued !== n) return;  // a move is being gathered already
  queueMicrotask(() => { const k = queued; queued = 0; moving.push(k); history.go(-k); });
}

function opened(layer: Layer) {
  layers.push(layer);
  if (busy()) { later.push(layers.length); return; }
  if (mine(layers.length)) return;  // Back led to this layer's own step and the page opened it again (a tab's side panel): that step is its step
  step(layers.length);
}

/** Closed from the page (its own button, Esc, a click outside): the history goes back to the step of what is still
 * open, taking out every step above it. Several layers can close together (the side panel and a stack the arrows
 * opened): each left behind would cost a Back that does nothing. When a tab was stepped to since (a step not made for
 * a layer), the steps stay, and do nothing. */
function closed(layer: Layer) {
  const at = layers.indexOf(layer);
  if (at < 0) return;  // Back closed it: its step is gone already
  layers.splice(at, 1);
  if (later.includes(at + 1)) { later = later.filter(n => n <= layers.length); return; }  // its step was not added yet: it never will be
  later = later.filter(n => n <= layers.length);
  const st = history.state as Step;
  if (!st?.top) return;
  const there = (st.layers ?? 0) - moving.reduce((a, b) => a + b, 0) - queued;  // the steps in the history once the moves asked are done
  const extra = there - (layers.length - later.length);                     // more than the layers still open have
  if (extra > 0) takeBack(extra);
}

window.addEventListener('popstate', e => {
  if (moving.length) {
    moving.shift();
    if (!busy()) { const n = later; later = []; for (const k of n) if (k <= layers.length) step(k); }  // the steps put off meanwhile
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
