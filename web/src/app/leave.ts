// The side panel's image leaving the gallery (deleted, deleted for good, restored from the Trash view): the panel
// moves on to the next image, as → does, or to the one before, as ← does, when it was the last one.
import { galleryItems } from '../features/gallery/useGallery';
import { panelSubject, session } from '../store/session';

/** Where the panel goes once these images are gone: called before they go, applied once they have (moveOn). */
export function nextAfter(gone: number[]): { id: number } | null | undefined {
  const d = panelSubject();
  if (d?.kind !== 'image' || !gone.includes(d.id)) return undefined;  // the panel shows something else: it stays
  const items = galleryItems(), i = items.findIndex(x => x.id === d.id), out = new Set(gone);
  const ok = (j: number) => items[j] && !out.has(items[j].id) && !items[j].making;
  for (let j = i + 1; j < items.length; j++) if (ok(j)) return { id: items[j].id };
  for (let j = i - 1; j >= 0; j--) if (ok(j)) return { id: items[j].id };
  return null;  // nothing left to show: the panel closes
}

export function moveOn(to: { id: number } | null | undefined) {
  if (to === undefined) return session().set({ picked: new Set() });
  session().set({ picked: new Set(), ...(to ? { current: to.id, detail: { kind: 'current' as const } } : { detail: null }) });
}
