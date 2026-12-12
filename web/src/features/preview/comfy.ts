// ComfyUI's running task: cancelling it, and its menu (the live preview, the side panel).
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import { K } from '../../api/keys';
import type { ComfyStatus } from '../../api/types';
import { ask, showMenu, toast, toastError } from '../../ui';
import { session } from '../../store/session';
import { openJob } from '../canvas/actions';
import { jobEntries } from '../attributes/Edit';

/** The running job, as the live preview acts on it: its side panel (a click, Enter), a new task from it (a double
 *  click, Space). */
const runningId = () => queryClient.getQueryData<ComfyStatus>([K.status])?.running_id ?? null;
export function showRunning() { const id = runningId(); if (id) session().set({ detail: { kind: 'task', id } }); else toast('No job is running.'); }
export function newTaskFromRunning() { const id = runningId(); if (id) session().set({ gen: { task: id } }); else toast('No job is running.'); }

/** A job cancelled, waiting or running (the queue's own cancel: a running one is interrupted). */
export async function cancelTask(id: string | null | undefined) {
  if (!id) return toast('No job is running.');
  if (!await ask({ title: 'Cancel this job?', message: 'The job will be cancelled.', action: 'Cancel job', danger: true, cancel: 'Keep' })) return;
  try {
    const r = await ok(client.POST('/api/queue/cancel', { body: { ids: [id] } }));
    toast(r.cancelled ? 'Job cancelled.' : 'The job had already ended.');
    refresh.queue(); refresh.images();
  } catch (e) { toastError(e); }
}

/** The running task's menu; it acts on this task even if another starts meanwhile. */
/** The running task's menu (inPanel: it's the side panel's already): what any job gets. */
export function taskMenu(id: string | null, x: number, y: number, inPanel = false) {
  if (!id) return showMenu(x, y, [{ h: 'No job is running.' }]);
  showMenu(x, y, [{ label: 'New task...', run: () => session().set({ gen: { task: id } }) },
    ...jobEntries([id]),
    { label: 'Open in canvas', run: () => openJob(id) },
    ...(inPanel ? [] : [{ label: 'Show in side panel', run: () => session().set({ detail: { kind: 'task', id } }) }]), '-',
    { label: 'Cancel this job', danger: true, run: () => cancelTask(id) }]);
}
