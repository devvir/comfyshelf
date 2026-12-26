// What happens on the server (an image arrived, a job ended...: app/events.py), as it happens, for whatever on the
// page wants to react: onEvent('image.arrived', e => ...) returns how to stop listening; useEvent does the same
// for a component's lifetime. Reactions that belong to no component are files of their own,
// features/<name>/listeners.ts, found by name (app/listeners.ts).
//
// One stream per page (/api/events, the space it shows). When it drops and comes back, 'stream.back' is said:
// what happened meanwhile was not kept, so listeners read again what they show.
import { useEffect, useRef } from 'react';

export interface ServerEvent {
  name: string;
  profile: number | null;
  data: Record<string, unknown>;
  at: number;
  /** The page (tab) whose request made it happen; mine: this page did it (and showed it already). */
  mine: boolean;
}
type Handler = (e: ServerEvent) => void;

/** This page, as the server hears of it (X-Client on every request: api/client.ts). */
export const PAGE_ID = Math.random().toString(36).slice(2) + Date.now().toString(36);

const handlers = new Map<string, Set<Handler>>();

/** Listen to some events (by name; 'stream.back' too). Returns how to stop. */
export function onEvent(names: string | string[], fn: Handler): () => void {
  const list = Array.isArray(names) ? names : [names];
  for (const n of list) { if (!handlers.has(n)) handlers.set(n, new Set()); handlers.get(n)!.add(fn); }
  return () => { for (const n of list) handlers.get(n)?.delete(fn); };
}

/** onEvent while the component is there (the newest fn is called). */
export function useEvent(names: string | string[], fn: Handler): void {
  const latest = useRef(fn);
  latest.current = fn;
  const key = Array.isArray(names) ? names.join(',') : names;
  useEffect(() => onEvent(key.split(','), e => latest.current(e)), [key]);
}

/** Say an event to its listeners (the stream does; tests may). */
export function dispatch(e: ServerEvent): void {
  for (const fn of [...(handlers.get(e.name) ?? [])]) {
    try { fn(e); } catch (err) { console.error(`a listener of ${e.name}`, err); }  // one failing spoils nothing for the others
  }
}

/** A function called `ms` after the first of a few calls (many events, one reaction), and, while calls keep coming,
 * at most once every `gap` ms: a queue finishing a job a second (an Inspect run over thousands of images) refreshes
 * what it shows every few seconds, not on every event. The last call is never lost. */
export function gathered(fn: () => void, ms = 300, gap = 2000): () => void {
  let t: ReturnType<typeof setTimeout> | undefined, last = -Infinity;
  const run = () => { t = undefined; last = Date.now(); fn(); };
  return () => {
    if (t) return;  // one is coming, and reads what this call says too
    t = setTimeout(run, Math.max(ms, last + gap - Date.now()));
  };
}

/** A function called at once, then at most once per wait while calls keep coming (the last one is never lost):
 * for a costly reaction to something that happens every few seconds for hours. */
export function spaced(fn: () => void, ms: number): () => void {
  let last = 0, t: ReturnType<typeof setTimeout> | undefined;
  const run = () => { t = undefined; last = Date.now(); fn(); };
  return () => {
    if (t) return;
    const wait = last + ms - Date.now();
    if (wait <= 0) run(); else t = setTimeout(run, wait);
  };
}

let source: EventSource | null = null;
let from = 0;  // the server's time when what the page shows began to be read (GET /api/access: now)
let again: ReturnType<typeof setTimeout> | undefined;

/** The stream opened anew: for another user or space (the server fixes both when it opens: features/access/identity.ts). at: the server's time when it said who. */
export function reconnect(at: number): void {
  clearTimeout(again);
  open = false;
  source?.close();
  source = null;
  from = at;
  seen = false;  // someone else's stream now: its first hello is a first one
  connect();
}

let seen = false;  // the stream has said hello before: the next hello means it was away (a drop, or a refusal tried again)
let open = false;  // the stream is working now (its hello came, and it has not dropped since)

/** Whether the server's events come through now: while they don't (a proxy holding them, the stream down), what they
 * keep fresh is read every few seconds instead (SAFETY in api/queries.ts). */
export const live = (): boolean => open;

/** fn called every `ms` while the events do not come through (and never while they do): what waits for an event
 * still sees the change. Returns how to stop. */
export function whileDown(fn: () => void, ms = 3000): () => void {
  const t = setInterval(() => { if (!open) fn(); }, ms);
  return () => clearInterval(t);
}

/** The page's stream (once). The browser reconnects by itself after a drop; after a refusal (the server restarting,
 * a session that ended) it does not, so that is tried again here. */
export function connect(): void {
  if (source || typeof EventSource === 'undefined') return;
  // what happened since then is sent first: the page reads what it shows before its stream is open
  // (one that was there before is back: everything is read again, stream.back)
  const mine = source = new EventSource(seen ? '/api/events' : `/api/events?since=${from}`);
  mine.onerror = () => {
    open = false;
    if (mine.readyState !== EventSource.CLOSED || source !== mine) return;  // the browser is retrying, or another stream took over
    source = null;
    again = setTimeout(connect, 5000);
  };
  source.onmessage = m => {
    let raw: { name: string; profile?: number | null; data?: Record<string, unknown>; at?: number; origin?: string | null };
    try { raw = JSON.parse(m.data); } catch { return; }
    if (raw.name === 'hello') {
      open = true;
      if (seen) dispatch({ name: 'stream.back', profile: raw.profile ?? null, data: {}, at: Date.now() / 1000, mine: false });
      seen = true;
      return;
    }
    dispatch({ name: raw.name, profile: raw.profile ?? null, data: raw.data ?? {}, at: raw.at ?? Date.now() / 1000, mine: raw.origin === PAGE_ID });
  };
}
