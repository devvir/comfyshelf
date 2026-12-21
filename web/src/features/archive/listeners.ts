// The model archive as the server tells it (archive.changed): the move under way goes into the list as it is said,
// about once a second; anything else (a move asked for, done or failed, the archive reached or lost) reads the
// archive again, and a move done (moved) reads again what lists the models.
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { onEvent } from '../../lib/events';

type State = { progress: unknown };

onEvent('archive.changed', e => {
  const { progress, moved } = e.data as { progress?: unknown; moved?: string };
  if (progress) {
    queryClient.setQueryData<State>([K.archive], s => s && { ...s, progress });
    return;
  }
  void queryClient.invalidateQueries({ queryKey: [K.archive] });
  if (moved) for (const k of [K.models, K.enhance, K.workflows, K.genTemplate]) void queryClient.invalidateQueries({ queryKey: [k] });  // a model came or went
});
