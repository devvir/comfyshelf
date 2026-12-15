// Checkboxes down a list, as lists everywhere work: a click picks one, Shift+click everything from the last one
// clicked to this one (on or off, as the clicked one goes), and the whole list at once.
import { useRef } from 'react';

export function useChecks(order: string[], picked: Set<string>, setPicked: (s: Set<string>) => void) {
  const anchor = useRef<string | null>(null);
  const set = (id: string, on: boolean, range: boolean) => {
    const n = new Set(picked), a = anchor.current ? order.indexOf(anchor.current) : -1, b = order.indexOf(id);
    const ids = range && a >= 0 && b >= 0 ? order.slice(Math.min(a, b), Math.max(a, b) + 1) : [id];
    for (const i of ids) if (on) n.add(i); else n.delete(i);
    anchor.current = id;
    setPicked(n);
  };
  return {
    /** The props of one item's Check. */
    check: (id: string) => ({ checked: picked.has(id), onChange: (on: boolean, range: boolean) => set(id, on, range) }),
    /** Every item of the list picked (with what else was picked), or, when all are, none of them. */
    all: order.length > 0 && order.every(i => picked.has(i)),
    toggleAll: () => {
      const n = new Set(picked), every = order.every(i => picked.has(i));
      for (const i of order) if (every) n.delete(i); else n.add(i);
      setPicked(n);
    },
  };
}
