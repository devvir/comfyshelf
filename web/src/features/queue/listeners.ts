// The queue and the engine's status read again when jobs are added, start, end or are moved, in this page or
// anywhere else; a running job's progress (job.progress) goes into the status as it is said, without reading it.
import { K } from '../../api/keys';
import { queryClient, refresh } from '../../api/queries';
import type { ComfyStatus } from '../../api/types';
import { gathered, onEvent } from '../../lib/events';

const again = gathered(() => void refresh.queue(), 150);
onEvent(['job.queued', 'job.started', 'job.ended', 'queue.empty', 'queue.changed', 'image.queued', 'stream.back'], again);

type Progress = NonNullable<NonNullable<ComfyStatus['live']>['progress']>;
onEvent('job.progress', e => {
  const { id, progress } = e.data as { id: string; progress: Progress };
  let known = false;
  queryClient.setQueriesData<ComfyStatus>({ queryKey: [K.status] }, s => {
    if (!s || !(s.running_ids ?? []).includes(id)) return s;
    known = true;
    if (s.running_id !== id || !s.live) return s;  // another card's job: the preview box shows its own
    return { ...s, live: { ...s.live, progress }, task: s.task ? { ...s.task, elapsed: progress.elapsed } : s.task };
  });
  if (!known) again();  // a job the status doesn't know runs yet: read it
});

const scans = gathered(() => void queryClient.invalidateQueries({ queryKey: [K.jobs] }), 200);
onEvent(['scan.changed', 'stream.back'], scans);
