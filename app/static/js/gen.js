// The "New task" window: settings, seeds, the plan (what is new) and queueing in ComfyUI.
import { $, esc, num, api, jpost, toast, errText } from './util.js';
import { pollComfy } from './comfy.js';
import { previewUrl, autoOpenPreview } from './preview.js';

const G = { t: null, ctl: null, seedPicked: false };
let planT;
export const genOpen = () => $('#gen').classList.contains('open');
const optList = (arr, cur) => (arr.includes(cur) || cur == null ? arr : [cur, ...arr]).map(v => `<option ${v === cur ? 'selected' : ''} value="${esc(v)}">${esc(v)}</option>`).join('');
const fail = e => { const m = esc(typeof e === 'string' ? e : errText(e)); $('#gplan').innerHTML = `<div style="color:var(--bad)" title="${m}">${m}</div><small></small>`; };

export async function openGen(src) {  // src: {image: id}, {prompt: hash | "alias:name"} or {task: ComfyUI prompt_id}
  $('#gbody').innerHTML = '<p style="color:var(--muted)">Loading…</p>'; $('#gplan').textContent = ''; $('#gsub').textContent = '';
  $('#gsend').disabled = true; $('#gsend').textContent = 'Queue';
  $('#gen').classList.add('open');
  let t;
  try { t = await api('/api/gen/template?' + new URLSearchParams(src)); }
  catch (e) { $('#gbody').innerHTML = `<div class="warnbox">${esc(errText(e))}</div>`; return; }
  G.t = t; G.seedPicked = false;
  const d2 = t.loras.find(l => l.dmd2);
  $('#gsub').textContent = t.task_id ? 'from the running task' : `from image #${t.image_id}${src.prompt ? ', the newest of this prompt' : ''}`;
  $('#gbody').innerHTML = `<div>
      <div class="src"><img src="${t.thumb || previewUrl()}" alt=""><div style="font-size:13px;line-height:1.6">${esc(t.model)}<br>seed ${t.seed} · CFG ${num(t.cfg)} · ${t.steps} steps<br>${esc(t.sampler)} | ${esc(t.scheduler)}</div></div>
      <h4>Positive</h4><div class="txt">${esc(t.positive)}</div>
      <h4>Negative</h4><div class="txt">${esc(t.negative || '—')}</div>
      <h4>LoRAs</h4>${t.loras.filter(l => !l.dmd2).map(l => `<div class="lora">${esc(l.name)} <small style="color:var(--muted)">${num(l.strength)}</small></div>`).join('') || '<div class="lora" style="color:var(--muted)">none besides DMD2</div>'}
      <label class="lora"><input type="checkbox" id="g_dmd2" ${t.has_dmd2 ? 'checked' : ''} ${t.dmd2_available ? '' : 'disabled'} style="min-height:0"> DMD2 ${d2 ? `<small style="color:var(--muted)">${esc(d2.name)}</small>` : t.dmd2_available ? '' : '<small style="color:var(--muted)">(no DMD2 LoRA in ComfyUI)</small>'}</label>
    </div>
    <div class="form">
      ${t.comfy.ok ? '' : `<div class="warnbox">${esc(t.comfy.error)}</div>`}
      <label for="g_model">Model</label><select id="g_model" ${t.can_change_model ? '' : 'disabled title="No checkpoint loader in this workflow"'}>${optList(t.comfy.checkpoints || [], t.model_file)}</select>
      <label for="g_sampler">Sampler</label><select id="g_sampler">${optList(t.comfy.samplers || [], t.sampler)}</select>
      <label for="g_scheduler">Scheduler</label><select id="g_scheduler">${optList(t.comfy.schedulers || [], t.scheduler)}</select>
      <label for="g_cfg">CFG</label><input id="g_cfg" type="number" step="0.1" min="0" value="${t.cfg}">
      <label for="g_steps">Steps</label><input id="g_steps" type="number" step="1" min="1" value="${t.steps}">
      <div class="seeds" role="radiogroup" aria-label="Seeds">
        <label class="nofield"><input type="radio" name="gseed" value="same" id="g_same" disabled> <span>This same seed (${t.seed})</span></label>
        <label><input type="radio" name="gseed" value="random" id="g_rnd" checked> <input type="number" id="g_random" min="1" max="1000" value="10"> random seeds</label>
        <label><input type="radio" name="gseed" value="list"> <input type="text" id="g_list" placeholder="1-100, 250" value="1-100" autocomplete="off"> range</label>
        <small style="color:var(--muted)">Done tasks are skipped</small>
      </div>
    </div>`;
  plan();
}

function req() {
  const t = G.t, v = id => $('#' + id).value;
  return { image_id: t.image_id, task_id: t.task_id, model: t.can_change_model ? v('g_model') : null, sampler: v('g_sampler'), scheduler: v('g_scheduler'),
    cfg: parseFloat(v('g_cfg')), steps: parseInt(v('g_steps'), 10), dmd2: $('#g_dmd2').checked,
    seed_mode: $('input[name=gseed]:checked').value, seed_spec: v('g_list'), count: parseInt(v('g_random'), 10) || 1 };
}
// "this same seed" only makes sense once a setting differs; it's picked then, unless a seed option was chosen by hand
function changed() {
  const t = G.t, r = req();
  return (t.can_change_model && r.model !== t.model_file) || r.sampler !== t.sampler || r.scheduler !== t.scheduler
    || r.cfg !== t.cfg || r.steps !== t.steps || r.dmd2 !== t.has_dmd2;
}
function syncSame() {
  const ch = changed(), same = $('#g_same');
  if (ch && same.disabled && !G.seedPicked) same.checked = true;
  same.disabled = !ch;
  if (!ch && same.checked) $('#g_rnd').checked = true;
}
function planSoon() { clearTimeout(planT); $('#gplan').innerHTML = '<div>checking…</div><small></small>'; planT = setTimeout(plan, 250); }  // Queue stays usable: the server re-checks on submit
async function plan() {
  G.ctl?.abort(); const ctl = G.ctl = new AbortController();
  try {
    const r = await jpost('/api/gen/plan', req(), { signal: ctl.signal });
    if (ctl !== G.ctl) return;
    const parts = [`<b>${r.send} new job${r.send === 1 ? '' : 's'}</b>`];
    if (r.exist) parts.push(`${r.exist} already exist${r.exist === 1 ? 's' : ''}`);
    if (r.queued) parts.push(`${r.queued} already queued`);
    const seeds = r.seeds.length ? `seeds ${r.seeds.join(', ')}` : '';
    $('#gplan').innerHTML = `<div>${parts.join(' · ')}</div><small title="${esc(seeds)}">${esc(seeds)}</small>`;
    $('#gsend').textContent = r.send ? `Queue ${r.send} job${r.send === 1 ? '' : 's'}` : 'Nothing new';
    $('#gsend').disabled = !r.send || !G.t.comfy.ok;
  } catch (e) {
    if (e.name === 'AbortError') return;
    fail(e); $('#gsend').disabled = true;
  }
}

const body = $('#gbody');
body.addEventListener('change', e => {
  if (e.target.name === 'gseed') G.seedPicked = true;
  if (e.target.matches('.seeds input[type=number],.seeds input[type=text]')) return;
  syncSame();
  if (!e.target.matches('input[type=number],input[type=text]')) planSoon();  // text fields already re-planned on input; a re-plan on blur would race the Queue click
});
body.addEventListener('input', e => { if (e.target.matches('input[type=number],input[type=text]')) { if (!e.target.closest('.seeds')) syncSame(); planSoon(); } });
body.addEventListener('focusin', e => {  // typing in a seed field picks its option
  const l = e.target.closest('.seeds label'), radio = l?.querySelector('[type=radio]');
  if (radio && e.target !== radio && !radio.checked) { radio.checked = true; G.seedPicked = true; planSoon(); }
});
export function closeGen() { G.ctl?.abort(); clearTimeout(planT); $('#gen').classList.remove('open'); }
$('#gcancel').onclick = closeGen;
$('#gen').addEventListener('click', e => { if (e.target.id === 'gen') closeGen(); });
$('#gsend').onclick = async e => {
  const front = e.shiftKey;  // like ComfyUI's own Queue button
  $('#gsend').disabled = true;
  try {
    const r = await jpost('/api/gen/submit', { ...req(), front });
    if (r.error && !r.sent) { fail(r.error); $('#gsend').disabled = false; return; }
    const skipped = r.skipped_existing + r.skipped_queued;  // the window stays open for the next variation
    toast(`Queued ${r.sent} job${r.sent === 1 ? '' : 's'}${front ? ' at the top' : ''}${skipped ? `, skipped ${skipped}` : ''}${r.error ? `. Stopped early: ${r.error}` : ''}`);
    autoOpenPreview(); pollComfy(); plan();
  } catch (e) { fail(e); $('#gsend').disabled = false; }
};
