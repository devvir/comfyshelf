// ComfyUI's running task: cancelling it, and its menu (the live preview, the side panel).
import { post } from '../../api/client';
import { refresh } from '../../api/queries';
import { showMenu } from '../../components/ContextMenu';
import { toast, toastError } from '../../components/notify';
import { session } from '../../store/session';

export async function cancelTask(id: string | null | undefined) {
  if (!id) return toast('Nothing running');
  try { await post('/api/comfy/interrupt', { prompt_id: id }); toast('Task cancelled'); refresh.queue(); } catch (e) { toastError(e); }
}

/** The running task's menu; it acts on this task even if another starts meanwhile. */
export function taskMenu(id: string | null, x: number, y: number) {
  if (!id) return showMenu(x, y, [{ h: 'Nothing running' }]);
  showMenu(x, y, [{ label: 'New task...', run: () => session().set({ gen: { task: id } }) },
    { label: 'Show in side panel', run: () => session().set({ detail: { kind: 'task', id } }) },
    { label: 'Cancel this task', danger: true, run: () => cancelTask(id) }]);
}
