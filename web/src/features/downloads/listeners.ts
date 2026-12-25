// Downloads as the server tells them: one started is listed at once, how far each is goes into the list as it is said
// (download.progress, about once a second), and one that ended is read again, with what lists the models (the canvas's
// loaders, Enhance's and New task's needs, Library > Workflows, the models in Tools), whichever tab or window asked for
// it. The list is also read now and then, slowly: a page whose events do not come through still catches up.
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { onEvent } from '../../lib/events';

onEvent('download.started', () => void queryClient.invalidateQueries({ queryKey: [K.downloads] }));  // on its way: shown at once, wherever it was asked for
onEvent('download.paused', () => void queryClient.invalidateQueries({ queryKey: [K.downloads] }));  // stopped where it was: every list says so

type Going = { id: string; done: number; total: number; state: string };
onEvent('download.progress', e => {
  const { id, done, total } = e.data as { id: string; done: number; total: number };
  // a word that was on its way as it was paused does not make it look on its way again
  queryClient.setQueryData<Going[]>([K.downloads], list => list?.map(d => d.id === id ? { ...d, done, total, state: d.state === 'paused' ? d.state : 'downloading' } : d));
});

let last = 0;
/** What lists the models, read again (once for downloads that end together). */
function arrived(): void {
  if (Date.now() - last < 500) return;
  last = Date.now();
  for (const k of [K.models, K.enhance, K.workflows, K.genTemplate]) void queryClient.invalidateQueries({ queryKey: [k] });
  void import('../manager/PacksFor').then(m => m.reloadNodes());  // the loaders list it now
}

onEvent('download.ended', e => {
  void queryClient.invalidateQueries({ queryKey: [K.downloads] });
  if (e.data.state === 'done') arrived();
});

const going = new Set<string>();  // downloads seen on their way in the list
queryClient.getQueryCache().subscribe(ev => {
  if (ev.type !== 'updated' || ev.query.queryKey[0] !== K.downloads) return;
  const list = ev.query.state.data as { id: string; state: string }[] | undefined;
  let done = false;
  for (const d of list ?? []) {
    if (d.state === 'downloading' || d.state === 'queued') going.add(d.id);
    else if (going.delete(d.id) && d.state === 'done') done = true;
  }
  if (done) arrived();
});
