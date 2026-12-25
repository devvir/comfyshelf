// The task windows kept for as long as the browser's tab is there, not only the page in it. A browser unloads a tab left
// in the background to free its memory, and reads the page again when its user comes back: a window put aside, or one
// with changes in it, was gone with the page. Each kind of window (opened.tsx) keeps its list here, with what was
// changed in each (its draft), and finds it again, put aside, when the page is read again.
//
// The tab's own storage: another tab has windows of its own. It is for one user in one space (draftsFor).
import { calmStorage } from '../../lib/storage';

export interface KeptWindow { req: unknown; draft?: unknown }
interface Kind { read: () => KeptWindow[]; restore: (list: KeptWindow[]) => void; clear: () => void }

const KEY = 'comfyshelf.tasks';
const kinds = new Map<string, Kind>();
let who: string | null = null;  // null: not known yet, nothing is read or written
const store = calmStorage(300, () => sessionStorage);

function saved(): Record<string, KeptWindow[]> {
  try {
    const all = JSON.parse(store.getItem(KEY) as string | null ?? 'null') as { who: string; kinds: Record<string, KeptWindow[]> } | null;
    return all && all.who === who ? all.kinds : {};
  } catch { return {}; }
}

/** A kind of window takes part: read gives its windows as they are now. */
export function keepWindows(name: string, kind: Kind): void {
  kinds.set(name, kind);
  if (who !== null) kind.restore(saved()[name] ?? []);
}

/** Something changed in a window, or one opened, closed or was put aside. */
export function draftsChanged(): void {
  if (who === null) return;
  const waiting = Object.entries(saved()).filter(([k]) => !kinds.has(k));  // a kind whose code is not loaded yet: its windows are still to come back
  store.setItem(KEY, JSON.stringify({ who, kinds: Object.fromEntries([...waiting, ...[...kinds].map(([k, x]) => [k, x.read()] as const)].filter(([, l]) => l.length)) }));
}

/** The page is for this user and space (access/identity.ts): their windows are back; the ones of anyone before are gone. */
export function draftsFor(next: string): void {
  if (who === next) return;
  const first = who === null;
  who = next;
  const mine = saved();
  for (const [name, k] of kinds) { if (!first) k.clear(); k.restore(mine[name] ?? []); }
  draftsChanged();
}
