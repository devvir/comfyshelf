// What a gallery tab shows again at once when it is opened again: the page it was on, and the list it last showed.
// Kept here, apart from the tabs themselves (tabs.ts) and from what reads the gallery (useGallery.ts), so that
// neither needs the other.
import type { ImagesPage } from '../../api/types';

const PAGES = 5;  // tabs whose last list is kept: the ones used last. Another tab reads its list when it is opened

let open = '';                                                    // the open tab
const lists = new Map<string, { key: string; data: ImagesPage }>();  // tab -> its last list, the tab used last at the end
let back: { sig: string; page: number } | null = null;            // a tab was just opened: the page it was on, for its list

/** The tab that is open now: what is read from here on is its. */
export function tabOpened(id: string) {
  open = id;
  const mine = lists.get(id);
  if (mine) { lists.delete(id); lists.set(id, mine); }
}

/** A tab closed: nothing of it is kept. */
export const tabClosed = (id: string) => { lists.delete(id); };

/** The open tab's list, as the server gave it (key: what was asked, last.ts's listKey). */
export function keepList(key: string, data: ImagesPage) {
  if (!open) return;
  lists.delete(open);
  lists.set(open, { key, data });
  while (lists.size > PAGES) lists.delete(lists.keys().next().value!);
}

/** A list some tab last showed for exactly what is asked now (null: none kept). */
export function keptList(key: string): ImagesPage | null {
  for (const l of lists.values()) if (l.key === key) return l.data;
  return null;
}

/** A tab is being opened on this list (its listSig), where it was on this page. */
export const returning = (sig: string, page: number) => { back = { sig, page }; };

/** The page a list starts on: the one its tab was on when the list is the tab just opened, else the first. Asked once. */
export function startPage(sig: string): number {
  const b = back;
  back = null;
  return b && b.sig === sig ? b.page : 0;
}
