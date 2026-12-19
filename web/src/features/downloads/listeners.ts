// A download that ended: every list of downloads is read again, and what lists the models (the canvas's loaders,
// Enhance's and New task's needs, Tools > Workflows, the models in Tools) sees the new file, whichever tab or window
// asked for it. Told by the server's events, and seen in the list of downloads itself (read every second while one
// is on its way): a page whose events do not come through (a proxy holding them) still sees the file.
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { onEvent } from '../../lib/events';

onEvent('download.started', () => void queryClient.invalidateQueries({ queryKey: [K.downloads] }));  // on its way: shown at once, wherever it was asked for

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
