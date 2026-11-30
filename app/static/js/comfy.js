// ComfyUI: how many jobs wait (on the Queue tab), the running task for the live preview, cancelling.
import { $, api, jpost, toast, errText } from './util.js';
import { showCtx } from './menu.js';
import { openGen } from './gen.js';
import { openTaskDetail } from './detail.js';
import { showTask, autoOpenPreview } from './preview.js';

let statusT, runningId = null;

export async function pollComfy() {
  clearTimeout(statusT);
  let s; try { s = await api('/api/comfy/status'); } catch (e) { s = { ok: false, error: e.message }; }
  const tab = $('#qtab'), count = $('#qcount');
  let busy = false;
  if (!s.ok) { count.textContent = 'offline'; count.className = 'count off'; tab.title = s.error || 'ComfyUI offline'; runningId = null; }
  else {
    const q = s.running + s.pending;
    busy = !!q;
    runningId = s.running_id || null;
    count.textContent = q || ''; count.className = 'count';
    tab.title = q ? `${q} in ComfyUI's queue${s.ours ? `, ${s.ours} from here` : ''}` : 'ComfyUI idle';
    if (s.failed_24h) tab.title += ` · ${s.failed_24h} failed in 24 h`;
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

$('#pvimg').addEventListener('dblclick', () => runningId ? openGen({ task: runningId }) : toast('Nothing running'));
$('#pvimg').addEventListener('contextmenu', e => {
  e.preventDefault();
  const id = runningId;  // fixed now: the menu acts on this task even if another starts meanwhile
  if (!id) return showCtx(e.clientX, e.clientY, [{ h: 'Nothing running' }]);
  showCtx(e.clientX, e.clientY, [{ label: 'New task...', run: () => openGen({ task: id }) },
    { label: 'Cancel this task', danger: true, run: () => cancelTask(id) },
    { label: 'Show in side panel', run: () => openTaskDetail(id) }]);
});
