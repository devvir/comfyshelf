// ComfyUI: queue status in the header, the live preview (ComfyUI-bleh's /bleh/last_preview), cancelling.
import { $, api, jpost, toast, errText } from './util.js';
import { showCtx } from './menu.js';
import { openGen } from './gen.js';
import { openTaskDetail } from './detail.js';
import { zoomable } from './zoom.js';

const S = { open: false, closedByUser: false, queued: 0, runningId: null, url: null, etag: null };
let statusT, previewT;
export const previewUrl = () => S.url || '/api/comfy/preview';
const pv = zoomable($('#pvimg'));

// the same <img> gets each new preview, so zoom and pan stay while a task runs
function pvImage(url) {
  const box = $('#pvimg');
  box.querySelector('.pmsg')?.remove();
  let im = box.querySelector('img');
  if (!im) { im = document.createElement('img'); im.alt = 'Latest preview'; box.prepend(im); }
  im.src = url;
}
function pvMessage(text) {
  const box = $('#pvimg');
  box.querySelector('img')?.remove(); pv.reset();
  let m = box.querySelector('.pmsg');
  if (!m) { m = document.createElement('div'); m.className = 'pmsg'; box.prepend(m); }
  m.textContent = text;
}

export async function pollComfy() {
  clearTimeout(statusT);
  let s; try { s = await api('/api/comfy/status'); } catch (e) { s = { ok: false, error: e.message }; }
  const el = $('#comfy');
  if (!s.ok) { el.textContent = 'ComfyUI offline'; el.title = s.error || ''; el.classList.add('off'); S.queued = 0; S.runningId = null; }
  else {
    const q = s.running + s.pending;
    S.runningId = s.running_id || null;
    el.classList.remove('off');
    el.textContent = q ? `ComfyUI: ${q} queued${s.ours ? ` (${s.ours} from here)` : ''}` : 'ComfyUI idle';
    el.title = `${s.url}. Click: live preview` + (s.failed_24h ? `\n${s.failed_24h} failed in 24 h` : '');
    $('#pvq').textContent = q ? `· ${q} queued` : '· idle';
    $('#pvminq').textContent = q ? `· ${q} queued` : '';
    $('#pvmin').classList.toggle('busy', !!q);
    if (q && s.ours) autoOpenPreview();
    if (q && !S.queued && S.open) pollPreview();  // speed up again when work starts
    S.queued = q;
  }
  statusT = setTimeout(pollComfy, s.ok && S.queued ? 2000 : 6000);
}

export function autoOpenPreview() { if (!S.open && !S.closedByUser) openPreview(); }
function openPreview() { S.open = true; $('#pv').classList.add('open'); $('#pvmin').hidden = true; pollPreview(); }
function closePreview() { S.open = false; S.closedByUser = true; $('#pv').classList.remove('open'); $('#pvmin').hidden = false; clearTimeout(previewT); }  // minimise, never gone

async function pollPreview() {
  clearTimeout(previewT);
  if (!S.open) return;
  let next = 5000;
  try {
    const r = await fetch('/api/comfy/preview', { headers: S.etag ? { 'if-none-match': S.etag } : {}, cache: 'no-store' });
    next = Math.max(1000, parseInt(r.headers.get('x-refresh-ms'), 10) || 5000);  // bleh says how often a new one can appear
    if (r.status === 200) {
      S.etag = r.headers.get('etag');
      const b = await r.blob();
      if (S.url) URL.revokeObjectURL(S.url);
      S.url = URL.createObjectURL(b);
      pvImage(S.url);
      if ($('#detail').dataset.task) $('#taskimg')?.setAttribute('src', S.url);  // the side panel shows the running task live
    } else if (r.status === 204) { pvMessage('No preview yet'); next = 1500; }
    else if (r.status !== 304) {
      let msg = 'No preview'; try { msg = (await r.json()).detail || msg; } catch (e) {}
      pvMessage(msg); next = 15000;
    }
  } catch (e) { next = 5000; }
  previewT = setTimeout(pollPreview, S.queued ? next : 10000);
}

export async function cancelTask(id) {
  if (!id) return toast('Nothing running');
  try { await jpost('/api/comfy/interrupt', { prompt_id: id }); toast('Task cancelled'); pollComfy(); }
  catch (e) { toast(errText(e)); }
}

$('#comfy').onclick = () => S.open ? closePreview() : (S.closedByUser = false, openPreview());
$('#comfy').onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('#comfy').click(); } };
$('#pvclose').onclick = closePreview;
$('#pvmin').onclick = () => { S.closedByUser = false; openPreview(); };
$('#pvimg').addEventListener('dblclick', () => S.runningId ? openGen({ task: S.runningId }) : toast('Nothing running'));
$('#pvimg').addEventListener('contextmenu', e => {
  e.preventDefault();
  const id = S.runningId;  // fixed now: the menu acts on this task even if another starts meanwhile
  if (!id) return showCtx(e.clientX, e.clientY, [{ h: 'Nothing running' }]);
  showCtx(e.clientX, e.clientY, [{ label: 'New task...', run: () => openGen({ task: id }) },
    { label: 'Cancel this task', danger: true, run: () => cancelTask(id) },
    { label: 'Show in side panel', run: () => openTaskDetail(id) }]);
});
