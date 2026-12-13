// What the queue's actions do to the list shown, as layers for hopeful() (api/hopeful.ts): cancelled jobs gone,
// moved jobs in their new place, the queue paused or running. Each gives the same result applied twice.
import { over, type Layer } from '../../api/hopeful';
import { K } from '../../api/keys';
import type { QueueData } from '../../api/types';

type Data = QueueData | undefined;

/** These jobs, gone from the queue. */
export function jobsGone(ids: string[]): Layer[] {
  const these = new Set(ids);
  return [over<Data>(K.queue, d => {
    if (!d || !(d.ids.some(i => these.has(i)) || (d.running && these.has(d.running.id)))) return d;
    const pending = d.pending.filter(j => !these.has(j.id)), left = d.ids.filter(i => !these.has(i));
    return { ...d, pending, ids: left, dups: d.dups.filter(i => !these.has(i)), running: d.running && these.has(d.running.id) ? null : d.running,
      total: Math.max(0, d.total - (d.ids.length - left.length)), shown: Math.max(0, d.shown - (d.ids.length - left.length)) };
  })];
}

/** Where the server puts a block of jobs (jobqueue.move): the same steps, on the list as it is shown. */
function moved(all: string[], ids: string[], to: string, ref?: string): string[] {
  const wanted = new Set(ids), moving = ids.filter(i => all.includes(i)), rest = all.filter(i => !wanted.has(i));
  if (!moving.length) return all;
  if (to === 'up' || to === 'down') {
    const at = all.flatMap((i, k) => wanted.has(i) ? [k] : []);
    const near = to === 'up' ? all.slice(0, at[0]).filter(i => !wanted.has(i)).pop() : all.slice(at[at.length - 1] + 1).find(i => !wanted.has(i));
    [to, ref] = near ? [to === 'up' ? 'before' : 'after', near] : [to === 'up' ? 'top' : 'bottom', undefined];
  }
  const k = to === 'top' ? 0 : to === 'bottom' ? rest.length : rest.indexOf(ref ?? '');
  if (k < 0) return all;
  const at = k + (to === 'after' ? 1 : 0);
  return [...rest.slice(0, at), ...moving, ...rest.slice(at)];
}

/** These jobs, moved (top, bottom, up, down, before or after another): where the list is in the queue's own order.
 *  Sorted or searched, the list does not show the queue's order, and nothing changes in it. */
export function jobsMoved(ids: string[], to: string, ref: string | undefined, inQueueOrder: boolean): Layer[] {
  if (!inQueueOrder) return [];
  const plans = new Map<string, { from: string; order: string[] }>();  // per list, worked out once from the list as it was: applied again, the same
  return [over<Data>(K.queue, (d, key) => {
    if (!d) return d;
    const k = JSON.stringify(key), was = d.ids.join();
    if (!plans.has(k)) plans.set(k, { from: was, order: moved(d.ids, ids, to, ref) });
    const { from, order } = plans.get(k)!;
    if (was !== from && was !== order.join()) return d;  // the list changed otherwise meanwhile: as the server says
    const by = new Map(d.pending.map(j => [j.id, j])), place = new Map(order.map((id, i) => [id, i]));
    const page = order.slice(d.offset, d.offset + d.limit).flatMap(id => by.get(id) ?? []);  // (a row from another page arrives with the next answer)
    return { ...d, ids: order, pending: page.map(j => ({ ...j, pos: (place.get(j.id) ?? 0) + 1 })) };
  })];
}

/** The queue paused, or running again. */
export const queuePaused = (paused: boolean): Layer[] => [over<Data>(K.queue, d => d && d.paused !== paused ? { ...d, paused } : d)];
