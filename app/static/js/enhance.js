// The Enhance window: a light second pass over images (Face: FaceDetailer; Textures: upscale + low denoise),
// for one image, the selection, or everything shown. Ctrl+click in the menu queues at once (Shift+click: at the
// top), unless ComfyUI lacks something: then the window opens to say what, with links.
import { $, esc, api, jpost, toast, errText, closeOutside } from './util.js';
import { st, filterParams, focus } from './state.js';
import { pollComfy } from './comfy.js';
import { autoOpenPreview } from './preview.js';

const E = { t: null, it: null, sel: [], sending: false };
export const enhOpen = () => $('#enh').classList.contains('open');
const muted = t => `<small style="color:var(--muted)">${t}</small>`;
const val = id => $('#' + id)?.value ?? '';
const fail = e => { const m = esc(typeof e === 'string' ? e : errText(e)); $('#eplan').innerHTML = `<div style="color:var(--bad)" title="${m}">${m}</div>`; };
const blocked = t => !t.comfy.ok || t.problem || t.missing.some(m => !m.optional);

// it: the image clicked; sel: the selected images (it may be one of them); now: 'end' | 'top' to queue at once
export async function openEnhance(kind, it, sel, now = null) {
  let t;
  try { t = await api(`/api/enhance/${kind}?image=${it.id}`); }
  catch (e) { return toast(errText(e)); }
  E.t = t; E.it = it; E.sel = sel.length > 1 && sel.some(x => x.id === it.id) ? sel : [];
  if (now && !blocked(t) && !t.missing.length) return send(now === 'top', true);
  draw();
  $('#enh').classList.add('open');
  $('#esend').focus();
}

function scopes() {
  const out = [['one', 'This image', 1]];
  if (E.sel.length) out.push(['sel', `Selected (${E.sel.length})`, E.sel.length]);
  if (st.tab === 'gallery' && st.total > Math.max(1, E.sel.length)) out.push(['all', `All shown (${st.total})`, st.total]);
  return out;
}

function draw() {
  const t = E.t, sc = scopes(), first = E.sel.length ? 'sel' : 'one';
  const scale = s => `${s}×` + (t.size[0] ? ` · ${Math.round(t.size[0] * s / 8) * 8}×${Math.round(t.size[1] * s / 8) * 8}` : '');
  $('#etitle').textContent = 'Enhance · ' + t.label;
  $('#ebody').innerHTML = `<img src="${t.thumb}" alt="">
    <div class="form">
      ${t.comfy.ok ? '' : `<div class="warnbox">${esc(t.comfy.error)}</div>`}
      ${t.problem ? `<div class="warnbox">${esc(t.problem)}</div>` : ''}
      ${t.missing.length ? `<div class="warnbox${blocked(t) ? '' : ' soft'}">${blocked(t) ? 'ComfyUI needs:' : 'Optional:'}<ul>${t.missing.map(m =>
        `<li><a href="${esc(m.url)}" target="_blank" rel="noopener">${esc(m.name)}</a> → ${esc(m.where)}${m.optional ? ` (${esc(m.optional)})` : ''}</li>`).join('')}</ul>
        ${muted('Restart ComfyUI after installing')}</div>` : ''}
      ${sc.length > 1 ? `<span class="lbl">Images</span><div class="scope" role="radiogroup" aria-label="Images">${sc.map(([v, label]) =>
        `<label><input type="radio" name="escope" value="${v}" ${v === first ? 'checked' : ''}> ${esc(label)}</label>`).join('')}</div>` : ''}
      <label for="e_denoise">Denoise</label><input id="e_denoise" type="number" step="0.05" min="0.05" max="1" value="${t.denoise}">
      ${t.kind === 'textures' ? `<label for="e_scale">Scale</label><select id="e_scale">${t.scales.map(s =>
        `<option value="${s}" ${s === t.scale ? 'selected' : ''}>${scale(s)}</option>`).join('')}</select>
        <label for="e_up">Upscaler</label>${(t.upscalers || []).length ? `<select id="e_up">${t.upscalers.map(f => `<option>${esc(f)}</option>`).join('')}</select>`
          : muted('none: plain resize')}` : ''}
      ${t.kind === 'face' && (t.detectors || []).length > 1 ? `<label for="e_det">Detector</label><select id="e_det">${t.detectors.map(f =>
        `<option>${esc(f)}</option>`).join('')}</select>` : ''}
      <label for="e_add">Add to prompt</label><input id="e_add" type="text" value="${esc(t.add)}" placeholder="words" autocomplete="off">
      <label for="e_seed" class="eone">Seed</label><input id="e_seed" class="eone" type="number" min="0" value="${t.seed ?? ''}">
      <span class="lbl emany">Seed</span><small class="emany" style="color:var(--muted)">each image's own</small>
    </div>`;
  syncScope();
}

function scope() { return $('input[name=escope]:checked')?.value || 'one'; }
function syncScope() {
  const one = scope() === 'one';
  for (const el of $('#ebody').querySelectorAll('.eone')) el.hidden = !one;
  for (const el of $('#ebody').querySelectorAll('.emany')) el.hidden = one;
  const n = scopes().find(s => s[0] === scope())[2], t = E.t;
  $('#esend').textContent = n > 1 ? `Queue ${n}` : 'Queue';
  $('#esend').disabled = !!blocked(t);
  $('#eplan').innerHTML = blocked(t) ? '<div>Can\'t queue this yet</div>' : n > 1 ? muted('Done ones are skipped') : '';
}

async function ids() {
  const s = scope();
  if (s === 'one') return [E.it.id];
  if (s === 'sel') return E.sel.map(x => x.id);
  const p = filterParams();
  if (focus()) p.set('focus', focus());
  p.set('sort', st.sort);
  const r = await api('/api/images/ids?' + p);
  if (r.usable > r.ids.length) toast(`The first ${r.ids.length} of ${r.usable}`);
  return r.ids;
}

async function send(front, direct = false) {
  const t = E.t;
  if (E.sending || blocked(t)) return;
  E.sending = true;
  if (!direct) $('#esend').disabled = true;
  try {
    const list = direct ? (E.sel.length ? E.sel.map(x => x.id) : [E.it.id]) : await ids();
    const body = direct ? { add: t.add } : {
      denoise: parseFloat(val('e_denoise')) || null, add: val('e_add'), scale: parseFloat(val('e_scale')) || null,
      upscaler: val('e_up') || null, detector: val('e_det') || null,
      seed: list.length === 1 && val('e_seed') !== '' ? parseInt(val('e_seed'), 10) : null };
    const r = await jpost('/api/enhance', { image_ids: list, kind: t.kind, front, ...body });
    if (r.error && !r.sent) throw new Error(r.error);
    const skip = [r.exists && `${r.exists} done`, r.queued && `${r.queued} queued`, r.failed && `${r.failed} failed`].filter(Boolean);
    toast(`${t.label}: queued ${r.sent}${front ? ' at the top' : ''}${skip.length ? ` · skipped ${skip.join(', ')}` : ''}`
      + (r.reasons.length ? ` (${r.reasons.join('; ')})` : '') + (r.error ? `. Stopped: ${r.error}` : ''));
    if (r.sent) { autoOpenPreview(); pollComfy(); }
    if (!direct && r.sent) closeEnhance();
  } catch (e) { if (direct) toast(errText(e)); else fail(e); }
  finally { E.sending = false; if (enhOpen()) syncScope(); }
}

export function closeEnhance() { $('#enh').classList.remove('open'); }
$('#ebody').addEventListener('change', e => { if (e.target.name === 'escope') syncScope(); });
$('#ecancel').onclick = closeEnhance;
closeOutside($('#enh'), closeEnhance);
$('#esend').onclick = e => send(e.shiftKey);  // Shift: at the top
$('#enh').addEventListener('keydown', e => {
  if (e.key !== 'Enter' || !(e.ctrlKey || e.metaKey || e.shiftKey)) return;
  e.preventDefault();
  send(e.shiftKey);
});
