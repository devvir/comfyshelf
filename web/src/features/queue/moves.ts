// The queue's own actions for jobs shown elsewhere (a card not generated yet in the gallery, the live preview): run
// first, run last, run on a card. The Queue tab has its own, which keep the order its list shows.
import { client, ok } from '../../api/client';
import { refresh } from '../../api/queries';
import { isRoot } from '../../app/who';
import { toast, toastError, type MenuEntry } from '../../ui';
import { hopeful, over } from '../../api/hopeful';
import { K } from '../../api/keys';
import type { QueueData } from '../../api/types';
import { runOnEntries } from './Cards';
import { plural } from '../../lib/format';

/** These jobs moved as one block, in this order, to the top or the bottom of the queue. */
export async function moveJobs(ids: string[], to: 'top' | 'bottom') {
  try {
    const r = await ok(client.POST('/api/queue/move', { body: { ids, to } }));
    const n = (k: number) => `${plural(k, 'job')}`;
    const where = to === 'top' ? 'to the top of the queue' : 'to the bottom of the queue';
    toast(r.moved ? `${n(r.moved)} moved ${where}.${r.skipped ? ` ${n(r.skipped)} had already started.` : ''}`
      : r.skipped ? `${ids.length === 1 ? 'This job has' : `The ${n(ids.length)} have`} already started.` : `Already ${to === 'top' ? 'at the top' : 'at the bottom'} of the queue.`);
  } catch (e) { toastError(e); }
  refresh.queue();
}

/** These jobs, waiting for a card free of other programs, run without waiting. Shown at once. */
export async function sendAnyway(ids: string[]) {
  const these = new Set(ids);
  try {
    await hopeful([over<QueueData | undefined>(K.queue, d => d && { ...d, pending: d.pending.map(j => these.has(j.id) && j.anyway ? { ...j, anyway: null, waits: null } : j) })],
      () => ok(client.POST('/api/queue/anyway', { body: { ids } })));
  } catch (e) { toastError(e); }
  refresh.queue();
}

/** A Queue submenu for these jobs: Top, Bottom, and Run on where there are several cards. Root only, as in the Queue tab. */
export function queueEntries(ids: string[]): MenuEntry[] {
  if (!ids.length || !isRoot()) return [];
  return [{ label: 'Queue', sub: [
    { label: 'Top', title: 'Run first', run: () => void moveJobs(ids, 'top') },
    { label: 'Bottom', title: 'Run last', run: () => void moveJobs(ids, 'bottom') },
    ...runOnEntries(ids)] }];
}
