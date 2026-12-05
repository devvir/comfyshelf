// ComfyUI's running task: cancelling it, and its menu (the live preview, the side panel).
import { client, ok } from '../../api/client';
import { refresh } from '../../api/queries';
import { ask, showMenu, toast, toastError } from '../../ui';
import { session } from '../../store/session';
import { openJob } from '../canvas/actions';
import { editJobLabels } from '../labels/LabelsDialog';

export async function cancelTask(id: string | null | undefined) {
  if (!id) return toast('Nothing running');
  if (!await ask({ title: 'Cancel the running task?', message: 'It stops now; its image is lost.', action: 'Cancel task', danger: true, cancel: 'Keep' })) return;
  try { await ok(client.POST('/api/comfy/interrupt', { body: { prompt_id: id } })); toast('Task cancelled'); refresh.queue(); } catch (e) { toastError(e); }
}

/** The running task's menu; it acts on this task even if another starts meanwhile. */
/** The running task's menu (inPanel: it's the side panel's already): what any job gets. */
export function taskMenu(id: string | null, x: number, y: number, inPanel = false, alias: string | null = null) {
  if (!id) return showMenu(x, y, [{ h: 'Nothing running' }]);
  showMenu(x, y, [{ label: 'New task...', run: () => session().set({ gen: { task: id } }) },
    { label: 'Collection & tags...', run: () => editJobLabels([id], alias) },
    { label: 'Open in canvas', run: () => openJob(id) },
    ...(inPanel ? [] : [{ label: 'Show in side panel', run: () => session().set({ detail: { kind: 'task', id } }) }]), '-',
    { label: 'Cancel this task', danger: true, run: () => cancelTask(id) }]);
}
