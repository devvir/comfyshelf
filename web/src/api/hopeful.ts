// Doing things at once. An action that can be expected to succeed (deleting, moving, rating, renaming) changes what
// the page shows immediately, then tells the server. If the server refuses, the page is put back as it was and the
// caller says why. Used by every such action, so they all behave alike.
//
// The change is described as layers: for the lists of one kind (a query key's first part: the gallery's pages, the
// queue), a function from what a list holds to what it should hold. While the request is on its way the layers stay
// over those lists: whatever the server sends meanwhile (a poll, a refresh after something else) has them applied
// again, so a row just deleted does not flicker back. A layer must give the same result applied twice.
import type { Query, QueryKey } from '@tanstack/react-query';
import { queryClient } from './queries';

export interface Layer<T = unknown> { of: string; change: (data: T, key: QueryKey) => T }
/** A layer over the lists of one kind (K.images, K.queue...). */
export const over = <T>(of: string, change: (data: T, key: QueryKey) => T): Layer => ({ of, change: change as Layer['change'] });

const pending = new Set<Layer>();
const put = (layers: Iterable<Layer>, only?: Query) => {
  for (const l of layers)
    for (const [key, data] of only ? [[only.queryKey, only.state.data] as const] : queryClient.getQueriesData({ queryKey: [l.of] }))
      if (data !== undefined && (!only || only.queryKey[0] === l.of)) {
        const next = l.change(data, key);
        if (next !== data) { writing = true; try { queryClient.setQueryData(key, next); } finally { writing = false; } }
      }
};
let writing = false;  // this file's own writes are not news from the server
queryClient.getQueryCache().subscribe(ev => {
  if (!pending.size || writing || ev.type !== 'updated' || ev.action.type !== 'success') return;
  put(pending, ev.query);
});

/** Changes still on their way to the server, for this kind of list: something that must not read the server's
 *  answer as final yet can ask. */
export const unsettled = (of: string) => [...pending].some(l => l.of === of);

/** Show the change now, then make it: the layers are applied at once and the request sent. It resolves with the
 *  server's answer. If the request fails, everything is put back as it was and the error is thrown on, for the
 *  caller to say (toastError). What the caller refreshes afterwards is its own business, as before. */
export async function hopeful<R>(layers: Layer[], request: () => Promise<R>): Promise<R> {
  const kinds = [...new Set(layers.map(l => l.of))];
  await Promise.all(kinds.map(of => queryClient.cancelQueries({ queryKey: [of] })));  // an answer already on its way would undo it
  const before = kinds.flatMap(of => queryClient.getQueriesData({ queryKey: [of] }));
  layers.forEach(l => pending.add(l));
  put(layers);
  try {
    return await request();
  } catch (e) {
    layers.forEach(l => pending.delete(l));
    writing = true;
    try { for (const [key, data] of before) queryClient.setQueryData(key, data); } finally { writing = false; }
    kinds.forEach(of => void queryClient.invalidateQueries({ queryKey: [of] }));  // and the truth, in case more had changed
    throw e;
  } finally {
    layers.forEach(l => pending.delete(l));
  }
}
