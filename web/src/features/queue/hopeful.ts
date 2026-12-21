// What the queue's actions do to the list shown, as layers for hopeful() (api/hopeful.ts): cancelled jobs gone,
// moved jobs in their new place, the queue paused or running. Each gives the same result applied twice.
import { over, type Layer } from '../../api/hopeful';
import { K } from '../../api/keys';
import type { QueueData } from '../../api/types';

type Data = QueueData | undefined;

/** These jobs, gone from the queue: off the page, and out of the counts (the next answer brings the rows below up). */
export function jobsGone(ids: string[]): Layer[] {
  const these = new Set(ids);
  return [over<Data>(K.queue, d => {
    if (!d || !(d.pending.some(j => these.has(j.id)) || d.running.some(j => these.has(j.id)))) return d;
    // a running job stays, stopping, until its engine has let go of it (that is when it is gone)
    const pending = d.pending.filter(j => !these.has(j.id)), running = d.running.map(j => these.has(j.id) ? { ...j, stopping: true } : j);
    const gone = Math.max(0, these.size - d.running.filter(j => these.has(j.id)).length);  // waiting ones: every id not running
    return { ...d, pending, running, total: Math.max(0, d.total - gone), shown: Math.max(0, d.shown - gone) };
  })];
}

/** Where the server puts a block of jobs (jobqueue.move): the same steps, on the page shown. null: the page alone
 *  can't tell (a neighbour, or the place, is on another page). */
function moved(page: string[], ids: string[], to: string, ref: string | undefined, first: boolean, last: boolean): string[] | null {
  const wanted = new Set(ids), moving = ids.filter(i => page.includes(i)), rest = page.filter(i => !wanted.has(i));
  if (!moving.length) return page;
  if (moving.length < ids.length) return null;  // jobs from other pages join the block
  if (to === 'up' || to === 'down') {
    const at = page.flatMap((i, k) => wanted.has(i) ? [k] : []);
    const near = to === 'up' ? page.slice(0, at[0]).filter(i => !wanted.has(i)).pop() : page.slice(at[at.length - 1] + 1).find(i => !wanted.has(i));
    if (!near && !(to === 'up' ? first : last)) return null;  // the neighbour is on the next page
    [to, ref] = near ? [to === 'up' ? 'before' : 'after', near] : [to === 'up' ? 'top' : 'bottom', undefined];
  }
  if (to === 'top' && !first) return rest;  // off to the first page
  if (to === 'bottom' && !last) return rest;  // off to the last page
  const k = to === 'top' ? 0 : to === 'bottom' ? rest.length : rest.indexOf(ref ?? '');
  if (k < 0) return null;
  const at = k + (to === 'after' ? 1 : 0);
  return [...rest.slice(0, at), ...moving, ...rest.slice(at)];
}

/** These jobs, moved (top, bottom, up, down, before or after another): where the list is in the queue's own order.
 *  Sorted or searched, the list does not show the queue's order, and nothing changes in it. */
export function jobsMoved(ids: string[], to: string, ref: string | undefined, inQueueOrder: boolean): Layer[] {
  if (!inQueueOrder) return [];
  const plans = new Map<string, { from: string; order: string[] }>();  // per list, worked out once from the page as it was: applied again, the same
  return [over<Data>(K.queue, (d, key) => {
    if (!d) return d;
    const k = JSON.stringify(key), page = d.pending.map(j => j.id), was = page.join();
    if (!plans.has(k)) {
      const order = moved(page, ids, to, ref, d.offset === 0, d.offset + d.limit >= d.shown);
      if (!order) return d;
      plans.set(k, { from: was, order });
    }
    const { from, order } = plans.get(k)!;
    if (was !== from && was !== order.join()) return d;  // the list changed otherwise meanwhile: as the server says
    const by = new Map(d.pending.map(j => [j.id, j]));
    return { ...d, pending: order.flatMap(id => by.get(id) ?? []).map((j, i) => ({ ...j, pos: d.offset + i + 1 })) };
  })];
}

/** The queue paused, or running again. */
export const queuePaused = (paused: boolean): Layer[] => [over<Data>(K.queue, d => d && d.paused !== paused ? { ...d, paused } : d)];
