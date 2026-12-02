// The live preview window: the image (zoomable), the task's settings on hover, step progress.
import { $, esc, num, forComfy, jobWorkflowUrl } from './util.js';
import { zoomable } from './zoom.js';

const P = { open: false, closedByUser: false, busy: false, url: null, etag: null, frame: null, task: null };
let timer;
const zoom = zoomable($('#pvimg'));
export const previewUrl = () => P.url || '/api/comfy/preview';

// the same <img> gets each new frame, so zoom and pan stay while a task runs
function showImage(url) {
  const box = $('#pvimg');
  box.querySelector('.pmsg')?.remove();
  let im = box.querySelector('img');
  if (!im) { im = document.createElement('img'); im.alt = 'Latest preview'; im.draggable = false; im.onload = fit; box.prepend(im); }
  im.src = url;
}

// the whole box at most 80% of the window high: a taller frame shrinks to fit, never pushing the header
// and the resize grip off screen
function fit() {
  const pv = $('#pv'), box = $('#pvimg'), im = box.querySelector('img');
  if (!im || !pv.classList.contains('open')) return;
  im.style.maxHeight = Math.max(80, innerHeight * 0.8 - (pv.offsetHeight - im.offsetHeight)) + 'px';
}
addEventListener('resize', fit);
function showMessage(text) {
  const box = $('#pvimg');
  box.querySelector('img')?.remove(); zoom.reset();
  let m = box.querySelector('.pmsg');
  if (!m) { m = document.createElement('div'); m.className = 'pmsg'; box.prepend(m); }
  m.textContent = text;
}

async function poll() {
  clearTimeout(timer);
  if (!P.open) return;
  let next = 5000;
  try {
    const r = await fetch('/api/comfy/preview', { headers: P.etag ? { 'if-none-match': P.etag } : {}, cache: 'no-store' });
    next = Math.max(1000, parseInt(r.headers.get('x-refresh-ms'), 10) || 5000);
    if (r.status === 200) {
      P.etag = r.headers.get('etag');
      const b = await r.blob();
      if (P.url) URL.revokeObjectURL(P.url);
      P.url = URL.createObjectURL(b);
      showImage(P.url);
      if ($('#detail').dataset.task) $('#taskimg')?.setAttribute('src', P.url);  // the side panel shows the running task live
    } else if (r.status === 204) { showMessage('No preview yet'); P.etag = null; next = 1500; }
    else if (r.status !== 304) {
      let msg = 'No preview'; try { msg = (await r.json()).detail || msg; } catch (e) {}
      showMessage(msg); next = 15000;
    }
  } catch (e) { next = 5000; }
  timer = setTimeout(poll, P.busy ? next : 10000);
}

export function openPreview() { P.open = true; P.closedByUser = false; $('#pv').classList.add('open'); $('#pvmin').hidden = true; poll(); }
export function closePreview() { P.open = false; P.closedByUser = true; $('#pv').classList.remove('open'); $('#pvmin').hidden = false; clearTimeout(timer); }  // minimise, never gone
export const previewOpen = () => P.open;
export function autoOpenPreview() { if (!P.open && !P.closedByUser) openPreview(); }

const dur = s => s == null ? '' : s < 60 ? `${Math.round(s)} s` : s < 3600 ? `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`
  : `${Math.floor(s / 3600)}:${String(Math.floor(s % 3600 / 60)).padStart(2, '0')}:${String(Math.round(s % 60)).padStart(2, '0')}`;
const speed = sps => !sps ? '' : sps >= 1 ? `${sps.toFixed(1)} s/it` : `${(1 / sps).toFixed(1)} it/s`;

// the settings shown over the image on hover
function infoHtml(t) {
  if (!t) return '';
  const row = (k, v) => v == null || v === '' ? '' : `<dt>${k}</dt><dd>${esc(v)}</dd>`;
  return `<dl>${row('prompt', t.prompt_alias || (t.prompt_hash ? '#' + t.prompt_hash.slice(0, 8) : ''))}${row('model', t.model)}
    ${row('loras', (t.loras || []).map(l => `${l.name} ${num(l.strength)}`).join(', '))}
    ${row('seed', t.seed)}${row('steps', t.steps)}${row('cfg', t.cfg == null ? null : num(t.cfg))}
    ${row('sampler', t.sampler ? `${t.sampler} | ${t.scheduler}` : null)}${row('denoise', t.denoise != null && t.denoise !== 1 ? num(t.denoise) : null)}
    ${row('size', t.size)}</dl>${t.positive ? `<p>${esc(t.positive)}</p>` : ''}`;
}

// called with every status poll
export function showTask(s) {
  requestAnimationFrame(fit);  // its text below may have changed height
  const t = s.task, pr = s.live?.progress, q = s.running + s.pending;
  P.task = t;
  if (q && !P.busy && P.open) poll();  // work started: poll at its pace again
  P.busy = !!q;
  $('#pvq').textContent = q ? `· ${q} queued` : '· idle';
  $('#pvinfo').innerHTML = infoHtml(t);
  const steps = pr && pr.max ? `${pr.value}/${pr.max}` : '';
  $('#pvminq').textContent = [steps, q ? `${q} queued` : ''].filter(Boolean).map(x => '· ' + x).join(' ');
  $('#pvmin').classList.toggle('busy', !!q);
  let line = '';
  if (t?.running && pr) line = [pr.node_title, steps, speed(pr.sec_per_step), pr.left != null ? `${dur(pr.left)} left` : ''].filter(Boolean).join(' · ');
  else if (t?.running) line = `Running ${dur(t.elapsed)}${t.ours ? '' : ' · queued in ComfyUI'}`;
  else if (t) line = 'Last task';
  $('#pvfoot').textContent = line;
  $('#pvfoot').title = t?.running && t.ours && !s.live?.connected ? 'No websocket connection to ComfyUI: no step progress' : line;
  $('#pvbar').style.setProperty('--p', pr && pr.max ? pr.value / pr.max : 0);
  $('#pv').classList.toggle('stepping', !!(t?.running && pr && pr.max));
  if (P.open && pr?.frame != null && pr.frame !== P.frame) poll();  // a new frame: fetch it now
  P.frame = pr?.frame ?? null;
}

// dragged out (onto ComfyUI's canvas), the preview carries its task's workflow; zoomed in, dragging pans instead
$('#pvimg').draggable = true;
$('#pvimg').addEventListener('dragstart', e => {
  if (!P.task?.prompt_id || e.target.closest('.ztools')) return e.preventDefault();  // before the first frame too
  forComfy(e, jobWorkflowUrl(P.task.prompt_id, P.task.prompt_alias));
  e.dataTransfer.effectAllowed = 'copy';
  const im = $('#pvimg img'); if (im) e.dataTransfer.setDragImage(im, 20, 20);
});

$('#pvclose').onclick = closePreview;
$('#pvmin').onclick = openPreview;
