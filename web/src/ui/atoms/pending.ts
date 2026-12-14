// A change that takes a moment (it goes to the server): the control shows the new value at once, with a spinner,
// and stays busy until the change is done and the value it is given has caught up. A change that fails goes back.
// Controls get this by their onChange returning a promise (Dropdown, Toggle, Segmented); busy keeps the spinner
// while something else is still applying it (the builder restarting the page, say).
import { useEffect, useRef, useState } from 'react';

const CATCH_UP_MS = 5000;  // a value that never comes back the same (the server changed it) stops waiting

export function usePending<T>(value: T, onChange: (v: T) => unknown, busy = false) {
  const [pending, setPending] = useState<{ v: T; done: boolean } | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => {  // done, and the value given has caught up: the control is the given value's again
    if (pending?.done && Object.is(value, pending.v)) setPending(null);
  }, [value, pending]);
  useEffect(() => () => clearTimeout(timer.current), []);
  const change = (v: T) => {
    const r = onChange(v) as Promise<unknown> | undefined;
    if (!r || typeof r.then !== 'function') return;
    setPending({ v, done: false });
    r.then(() => {
      setPending(p => p && Object.is(p.v, v) ? { v, done: true } : p);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => setPending(p => p && Object.is(p.v, v) ? null : p), CATCH_UP_MS);
    }, () => setPending(p => p && Object.is(p.v, v) ? null : p));  // failed: back to the value given
  };
  return { shown: pending ? pending.v : value, busy: busy || !!pending, change };
}

/** A press whose action takes a moment (onClick returns a promise): busy until the action is over, and no second
 *  press meanwhile. For every button (Button, IconButton). */
export function useBusyPress<E>(onClick?: (e: E) => unknown) {
  const [busy, setBusy] = useState(false), here = useRef(true);
  useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);
  const press = onClick && ((e: E) => {
    if (busy) return;
    const done = onClick(e);
    if (done instanceof Promise) { setBusy(true); void done.catch(() => {}).finally(() => { if (here.current) setBusy(false); }); }
  });
  return { busy, press };
}
