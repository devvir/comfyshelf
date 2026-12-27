// The page's points: named lists that features and extensions add to (tools, sections, windows, imageMenu...). The
// app's own entries are found by file name when the page is built; an extension's come with its page code, while the
// page is open, and go when it is switched off. Whoever shows a list asks it here and never who added to it.
import { useSyncExternalStore } from 'react';

const theirs = new Map<string, Record<string, unknown>>();  // each extension's lists (its page code's exports), by its id
const heard = new Set<() => void>();
let version = 0;

/** An extension's lists, or none any more. */
export function contribute(extension: string, lists: Record<string, unknown> | null) {
  if (lists) theirs.set(extension, lists); else if (!theirs.delete(extension)) return;
  version += 1;
  heard.forEach(f => f());
}
/** The extensions whose lists are in. */
export const contributing = () => [...theirs.keys()];
export const onPoints = (f: () => void) => { heard.add(f); return () => { heard.delete(f); }; };

/** What an extension offers the others (its page code's `offers`), while it runs. */
export const offeredBy = (extension: string): unknown => theirs.get(extension)?.offers ?? null;
export const pointsVersion = () => version;

export interface Point<T> {
  /** The list as it is now. */
  all: () => T[];
  /** The same, in a component: shown again when it changes. */
  use: () => T[];
}

/** A point: its name (what an extension exports its entries as), the app's own entries, and their order. */
export function point<T>(name: string, own: T[], by: (a: T, b: T) => number = () => 0): Point<T> {
  let at = -1, list: T[] = [];
  const all = () => {
    if (at !== version) {
      const added = [...theirs.values()].flatMap(x => Array.isArray(x[name]) ? x[name] as T[] : []);
      list = [...own, ...added].sort(by);
      at = version;
    }
    return list;
  };
  return { all, use: () => useSyncExternalStore(onPoints, all) };
}
/** The usual order: each entry says its place. */
export const byOrder = (a: { order: number }, b: { order: number }) => a.order - b.order;
