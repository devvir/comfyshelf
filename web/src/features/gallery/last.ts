// The gallery's page as last shown: kept by the browser, per user, so the same list shows at once when the gallery
// is opened again (after a reload, or an update that restarted the server), while the page as it is now is read.
// What is kept is what the page already showed this user.
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { ImagesPage } from '../../api/types';
import { perUser } from '../../store/kept';

const AT_MOST = 300;  // cards: a larger page (Compare's) is read again instead of kept

interface Last { key: string; data: ImagesPage | null; at: number; keep: (key: string, data: ImagesPage) => void }

export const useLastGallery = perUser(create<Last>()(persist(set => ({
  key: '', data: null, at: 0,
  keep: (key, data) => { if (data.items.length <= AT_MOST) set({ key, data, at: Date.now() }); },
}), { name: 'comfyshelf.gallery.last', partialize: s => ({ key: s.key, data: s.data, at: s.at }) })), 'comfyshelf.gallery.last');

/** What lists the same images: the space the page is in, and what is asked of the server. */
export const listKey = (space: number | null, params: unknown) => JSON.stringify([space, params]);

/** The kept page, if it is this list's and not older than a day. */
export function lastGallery(key: string): ImagesPage | null {
  const s = useLastGallery.getState();
  return s.data && s.key === key && Date.now() - s.at < 86_400_000 ? s.data : null;
}
