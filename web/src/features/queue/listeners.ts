// The queue and the engine's status read again when jobs are added, start, end or are moved, in this page or
// anywhere else; a running job's progress (job.progress) goes into the status as it is said, without reading it.
import { K } from '../../api/keys';
import { queryClient, refresh, refreshQueueSums } from '../../api/queries';
import type { ComfyStatus } from '../../api/types';
import { gathered, onEvent } from '../../lib/events';
import { ended } from './asking';

const again = gathered(() => void refresh.queue(), 150);
const sums = gathered(refreshQueueSums, 400, 5000);  // the whole queue's sums: seconds of work for a long one, and nothing waits on them
onEvent(['job.queued', 'job.started', 'job.ended', 'queue.empty', 'queue.changed', 'queue.held', 'image.queued', 'stream.back'], () => { again(); sums(); });
// jobs read in the background after they were queued (what each is, background/describe.py): the rows' summaries,
// and the sums that need them (duplicates, time left), are known only then
onEvent('jobs.read', () => { again(); sums(); });

// which jobs run, kept true between reads: a job that starts or ends is in the status at once (the read that follows
// only confirms it). Short jobs (an Inspect run: one a second per card) would otherwise be seen between two of them
const running = (s: ComfyStatus) => s.running_ids ?? (s.running_id ? [s.running_id] : []);
onEvent(['job.started', 'job.ended'], e => {
  const id = e.data.id as string;
  queryClient.setQueriesData<ComfyStatus>({ queryKey: [K.status] }, s => {
    if (!s) return s;
    const ids = e.name === 'job.started' ? [...new Set([...running(s), id])] : running(s).filter(x => x !== id);
    return { ...s, running_ids: ids, running_id: s.running_id && ids.includes(s.running_id) ? s.running_id : ids[0] ?? null };
  });
});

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

onEvent('order.done', e => ended(e.data as Parameters<typeof ended>[0]));

const scans = gathered(() => void queryClient.invalidateQueries({ queryKey: [K.jobs] }), 200);
onEvent(['scan.changed', 'stream.back'], scans);
