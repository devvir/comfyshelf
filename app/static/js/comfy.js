// ComfyUI: queue status in the header, the running task for the live preview, cancelling.
import { $, api, jpost, toast, errText } from './util.js';
import { showCtx } from './menu.js';
import { openGen } from './gen.js';
import { openTaskDetail } from './detail.js';
import { showTask, autoOpenPreview, openPreview, closePreview, previewOpen } from './preview.js';

let statusT, runningId = null;

export async function pollComfy() {
  clearTimeout(statusT);
  let s; try { s = await api('/api/comfy/status'); } catch (e) { s = { ok: false, error: e.message }; }
  const el = $('#comfy');
  let busy = false;
  if (!s.ok) { el.textContent = 'ComfyUI offline'; el.title = s.error || ''; el.classList.add('off'); runningId = null; }
  else {
    const q = s.running + s.pending;
    busy = !!q;
    runningId = s.running_id || null;
    el.classList.remove('off');
    el.textContent = q ? `ComfyUI: ${q} queued${s.ours ? ` (${s.ours} from here)` : ''}` : 'ComfyUI idle';
    el.title = `${s.url}. Click: live preview` + (s.failed_24h ? `\n${s.failed_24h} failed in 24 h` : '');
    showTask(s);
    if (q && s.ours) autoOpenPreview();
  }
  statusT = setTimeout(pollComfy, busy ? 1000 : 6000);
}

export async function cancelTask(id) {
  if (!id) return toast('Nothing running');
  try { await jpost('/api/comfy/interrupt', { prompt_id: id }); toast('Task cancelled'); pollComfy(); }
  catch (e) { toast(errText(e)); }
}

$('#comfy').onclick = () => previewOpen() ? closePreview() : openPreview();
$('#comfy').onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('#comfy').click(); } };
$('#pvimg').addEventListener('dblclick', () => runningId ? openGen({ task: runningId }) : toast('Nothing running'));
$('#pvimg').addEventListener('contextmenu', e => {
  e.preventDefault();
  const id = runningId;  // fixed now: the menu acts on this task even if another starts meanwhile
  if (!id) return showCtx(e.clientX, e.clientY, [{ h: 'Nothing running' }]);
  showCtx(e.clientX, e.clientY, [{ label: 'New task...', run: () => openGen({ task: id }) },
    { label: 'Cancel this task', danger: true, run: () => cancelTask(id) },
    { label: 'Show in side panel', run: () => openTaskDetail(id) }]);
});
