// A download that ended: every list of downloads is read again, and what lists the models (the canvas's loaders,
// Enhance's needs, Tools > Workflows, the models in Tools) sees the new file, whichever tab or window asked for it.
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { onEvent } from '../../lib/events';

onEvent('download.ended', e => {
  void queryClient.invalidateQueries({ queryKey: [K.downloads] });
  if (e.data.state !== 'done') return;
  void queryClient.invalidateQueries({ queryKey: [K.models] });
  void queryClient.invalidateQueries({ queryKey: [K.enhance] });
  void queryClient.invalidateQueries({ queryKey: [K.workflows] });
  void import('../manager/PacksFor').then(m => m.reloadNodes());  // the loaders list it now
});
