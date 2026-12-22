// The Queue as last shown (its first page, in the queue's own order): kept by the browser, per user, so the tab
// shows it at once when it is opened again (after a reload, or an update that restarted the server), while the list
// as it is now is read. What is kept is what the page already showed this user; the Finished list is left out.
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { QueueData } from '../../api/types';
import { perUser } from '../../store/kept';

interface Last { data: QueueData | null; at: number; space: number | null; keep: (data: QueueData, space: number | null) => void }

export const useLastQueue = perUser(create<Last>()(persist(set => ({
  data: null, at: 0, space: null,
  keep: (data, space) => set({ data: { ...data, finished: [] }, at: Date.now(), space }),
}), { name: 'comfyshelf.queue.last', partialize: s => ({ data: s.data, at: s.at, space: s.space }) })), 'comfyshelf.queue.last');

/** The kept list, if it is this space's and not older than a day. */
export function lastQueue(space: number | null): { data: QueueData; at: number } | null {
  const s = useLastQueue.getState();
  return s.data && s.space === space && Date.now() - s.at < 86_400_000 ? { data: s.data, at: s.at } : null;
}
