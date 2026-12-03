// The "New task" window: settings, seeds, the plan (what is new) and queueing in ComfyUI.
import { $, esc, api, jpost, jput, toast, errText, closeOutside } from './util.js';
import { showCtx } from './menu.js';
import { showTab } from './tabs.js';
import { pollComfy } from './comfy.js';
import { previewUrl, autoOpenPreview } from './preview.js';
import { P } from './prefs.js';

const G = { src: null, t: null, ctl: null, seedPicked: false };
let planT;
export const genOpen = () => $('#gen').classList.contains('open');
const opt = (v, cur, label = v, extra = '') => `<option ${v === cur ? 'selected' : ''} value="${esc(v)}" ${extra}>${esc(label)}</option>`;
const optList = (arr, cur) => (arr.includes(cur) || cur == null ? arr : [cur, ...arr]).map(v => opt(v, cur)).join('');
const fail = e => { const m = esc(typeof e === 'string' ? e : errText(e)); $('#gplan').innerHTML = `<div style="color:var(--bad)" title="${m}">${m}</div><small></small>`; };
const muted = t => `<small style="color:var(--muted)">${t}</small>`;
const val = id => $('#' + id)?.value ?? '';

// the prompt as typed now, to carry over when another model or workflow reloads the window
function promptNow() {
  if (!G.t) return null;
  const p = G.t.prompt;
  if (!p.editable) return null;
  const neg = $('#g_neg') ? val('g_neg') : G.neg ?? p.negative;
  return p.kind === 'gl' ? { g: val('g_g'), l: val('g_l'), negative: neg } : { positive: val('g_pos'), negative: neg };
}

// src: {image: id}, {prompt: hash | "alias:name"} or {task: ComfyUI prompt_id}; model/workflow: another model and its workflow
export async function openGen(src, model = '', workflow = '', shelfFirst = false, focus = '') {
  const again = G.t && genOpen() && G.src === src, seq = G.seq = (G.seq || 0) + 1;
  const keep = again ? { seeds: seedsNow(), prompt: promptNow(), picked: G.seedPicked, family: G.t.family, loras: lorasNow(),
    settings: settingsNow(), size: G.t.resizable ? [parseInt(val('g_w'), 10), parseInt(val('g_h'), 10)] : null, model: focus === 'g_model' } : null;
  if (!again) G.touched = new Set();  // what you changed by hand: it stays through other models and workflows
  G.src = src;
  $('#gplan').textContent = ''; $('#gsub').textContent = '';
  $('#gsend').disabled = true; $('#gsend').textContent = 'Queue';
  G.loading = true; if (!again) G.pending = null;
  if (!again) $('#gbody').innerHTML = '<p style="color:var(--muted)">Loading…</p>';
  $('#gen').classList.add('open');
  let t;
  try { t = await api('/api/gen/template?' + new URLSearchParams({ ...src, model, workflow, shelf_first: shelfFirst })); }
  catch (e) { if (seq === G.seq) $('#gbody').innerHTML = `<div class="warnbox">${esc(errText(e))}</div>`; return; }
  if (seq !== G.seq) return;  // a newer pick (arrowing through models) is on its way
  if (keep?.prompt) carryPrompt(t.prompt, keep.prompt);
  if (keep) carryChoices(t, keep);
  G.t = t; G.seedPicked = !!keep?.picked; G.neg = t.prompt.negative;
  if (!again) G.sent = null;
  if (!again) G.base = { ...t, prompt: { ...t.prompt }, settings: t.settings.map(x => ({ ...x })), loras: t.loras.map(x => ({ ...x })) };  // the image as it was
  $('#gsub').textContent = t.task_id ? 'from the running task' : `from image #${t.image_id}${src.prompt ? ', the newest of this prompt' : ''}`;
  $('#gbody').innerHTML = `<div>
      <div class="src"><img src="${t.thumb || previewUrl()}" alt=""><div style="font-size:13px;line-height:1.6">seed ${t.seed ?? '—'}</div></div>
      ${promptHtml(t)}
      ${t.loras.length ? `<h4>LoRAs</h4>${t.loras.map(l => `<label class="lora"><input type="checkbox" data-lora="${esc(l.key)}" ${l.on ? 'checked' : ''}
        ${l.file || l.on ? '' : 'disabled'} style="min-height:0"> ${esc(l.label)} ${l.file ? '' : muted('not downloaded')}</label>`).join('')}` : ''}
    </div>
    <div class="form">
      ${t.comfy.ok ? '' : `<div class="warnbox">${esc(t.comfy.error)}</div>`}
      ${t.problem ? `<div class="warnbox">${esc(t.problem)}</div>` : ''}
      ${t.warning ? `<div class="warnbox soft">${esc(t.warning)}</div>` : ''}
      ${t.missing.length ? `<div class="warnbox">Missing: ${t.missing.map(m => esc(m.file)).join(', ')} · <a href="#" data-tab-go="workflows">Workflows</a></div>` : ''}
      <label for="g_model">Model</label><select id="g_model" title="${esc(t.model)}">${t.models.map(g => `<optgroup label="${esc(g.label)}">${g.files.map(f =>
        opt(f.file, t.model, f.label, `data-family="${esc(g.family)}" title="${esc(f.file)}"`)).join('')}</optgroup>`).join('') || opt(t.model, t.model)}</select>
      <label for="g_wf">Workflow</label><span class="wfpick"><select id="g_wf" ${t.workflows.length < 2 ? 'disabled' : ''}>${t.workflows.map(w =>
        opt(w.name, t.workflow, wfLabel(w), w.error && w.name !== t.workflow ? 'disabled' : '')).join('')}</select>
        <button class="icon" id="g_open" title="Open workflow" aria-label="Open workflow">📂</button>
        ${t.workflow.startsWith('file:') && !t.problem ? '<button class="ghost" id="g_shelve" title="Copy it into the shelf">Add to shelf</button>' : ''}</span>
      ${t.resizable ? `<label for="g_w">Size</label><span class="wh"><input id="g_w" type="number" step="16" min="64" value="${t.size[0]}"> ×
        <input id="g_h" type="number" step="16" min="64" value="${t.size[1]}"></span>` : ''}
      ${t.settings.map(s => `<label for="g_${s.key}">${esc(s.label)}</label>${s.type === 'select'
        ? `<select id="g_${s.key}" data-set="${s.key}">${optList(s.options || [], s.value)}</select>`
        : `<input id="g_${s.key}" data-set="${s.key}" data-type="${s.type}" type="number" step="${s.type === 'int' ? 1 : 0.05}" min="0" value="${s.value ?? ''}">`}`).join('')}
      ${t.seedable ? `<div class="seeds" role="radiogroup" aria-label="Seeds">
        <label class="nofield"><input type="radio" name="gseed" value="same" id="g_same"> <span>This same seed (${t.seed})</span></label>
        <label><input type="radio" name="gseed" value="random" id="g_rnd" checked> <input type="number" id="g_random" min="1" max="1000" value="${P.gen_random_count}"> random seeds</label>
        <label><input type="radio" name="gseed" value="list"> <input type="text" id="g_list" placeholder="1-100, 250" value="${esc(P.gen_range)}" autocomplete="off"> range</label>
        ${muted('Done tasks are skipped')}
      </div>` : `<div class="seeds">${muted('No seed in this workflow: one task')}</div>`}
    </div>`;
  const ks = keep?.seeds;
  if (ks && t.seedable) { const r = $(`input[name=gseed][value=${ks.mode}]`); if (r && !r.disabled) r.checked = true; $('#g_random').value = ks.count; $('#g_list').value = ks.spec; }
  syncSame();
  if (focus) $('#' + focus)?.focus();  // keep arrowing through the list
  G.loading = false;
  if (t.problem || t.missing.length) { G.pending = null; $('#gplan').innerHTML = '<div>Can\'t queue this</div><small></small>'; return; }
  plan();
  if (G.pending != null) { const front = G.pending; G.pending = null; send(front); }  // Ctrl/Shift+Enter pressed while it loaded
}

const wfLabel = w => w.name === 'own' ? "This image's" : w.name.startsWith('file:') ? w.name.slice(5).replace(/^.*\//, '') + ' (file)'
  : w.name + (w.error ? ` (${w.error})` : '');

// a workflow of yours from ComfyUI's workflows folder: it must be for the model's family
async function openWorkflow(btn) {
  let files; try { files = await api('/api/workflows/files'); } catch (e) { return toast(errText(e)); }
  const r = btn.getBoundingClientRect();
  if (!files.length) return showCtx(r.left, r.bottom + 4, [{ h: 'No workflows in ComfyUI' }]);
  showCtx(r.left, r.bottom + 4, files.map(f => f.error ? { h: `${f.path}: ${f.error}` }
    : { label: `${f.path}${f.label ? ' · ' + f.label : ''}`, run: () => openGen(G.src, val('g_model'), 'file:' + f.path) }));
}

// what you changed by hand stays, whatever the model or workflow; within a family, another model also keeps the LoRA
// switches and settings as they are. The rest comes from the new model and workflow (their own size, steps...).
function carryChoices(t, keep) {
  const kin = keep.family === t.family, mine = k => G.touched.has(k);
  for (const l of t.loras) if (l.key in keep.loras && (kin || mine('lora:' + l.key)) && (l.file || !keep.loras[l.key])) l.on = keep.loras[l.key];
  for (const s of t.settings) {
    const v = keep.settings[s.key];
    if (!((kin && keep.model) || mine('set:' + s.key)) || v === undefined || Number.isNaN(v)) continue;
    if (s.type !== 'select' || (s.options || []).includes(v)) s.value = v;
  }
  if (mine('size') && t.resizable && keep.size?.every(n => n > 0)) t.size = keep.size;
}

// the typed prompt into the new window's shape (single text or G/L)
function carryPrompt(p, was) {
  if (!p.editable) return;
  const text = was.positive ?? (was.g === was.l || !was.l ? was.g : `${was.g}, ${was.l}`);
  if (p.kind === 'gl') { p.g = was.g ?? text; p.l = was.l ?? text; } else p.positive = text;
  p.negative = was.negative ?? p.negative;
}

function promptHtml(t) {
  const p = t.prompt;
  if (!p.editable) return `<h4>Prompt ${muted('built from several nodes')}</h4><div class="txt">${esc(p.positive)}</div>`;
  const ta = (id, v, rows = 5) => `<textarea id="${id}" rows="${rows}" spellcheck="false">${esc(v)}</textarea>`;
  return (p.kind === 'gl' ? `<h4>Prompt G</h4>${ta('g_g', p.g, 4)}<h4>Prompt L</h4>${ta('g_l', p.l, 3)}` : `<h4>Prompt</h4>${ta('g_pos', p.positive)}`)
    + (p.negative_used ? `<h4>Negative</h4>${ta('g_neg', p.negative, 2)}` : `<h4>Negative ${muted(`not used by ${esc(t.family_label)}`)}</h4>`);
}

function seedsNow() {
  const r = $('input[name=gseed]:checked');
  return r ? { mode: r.value, count: $('#g_random').value, spec: $('#g_list').value } : null;
}
function settingsNow() {
  const out = {};
  document.querySelectorAll('#gbody [data-set]').forEach(el => {
    out[el.dataset.set] = el.tagName === 'SELECT' ? el.value : el.dataset.type === 'int' ? parseInt(el.value, 10) : parseFloat(el.value);
  });
  return out;
}
function lorasNow() {
  return Object.fromEntries([...document.querySelectorAll('#gbody [data-lora]')].map(el => [el.dataset.lora, el.checked]));
}
function req() {
  const t = G.t, seeds = seedsNow() || { mode: 'same', count: 1, spec: '' };
  return { image_id: t.image_id, task_id: t.task_id, model: val('g_model') || t.model, workflow: t.workflow,
    prompt: promptNow(), size: t.resizable ? [parseInt(val('g_w'), 10), parseInt(val('g_h'), 10)] : null,
    settings: settingsNow(), loras: lorasNow(),
    seed_mode: seeds.mode, seed_spec: seeds.spec, count: parseInt(seeds.count, 10) || 1 };
}
// "this same seed" is picked once anything differs from the image (model, workflow, prompt, size, settings, LoRAs): it's
// for comparing. Unchanged, it would be the image itself: other seeds then. Unless a seed option was chosen by hand.
function changed() {
  const b = G.base, r = req(), p = b.prompt, now = r.prompt;
  const promptChanged = now && (p.kind === 'gl' ? now.g !== p.g || now.l !== p.l : (now.positive ?? now.g) !== p.positive)
    || (now && p.negative_used && now.negative !== p.negative);
  return G.t.workflow !== 'own' || r.model !== b.model || promptChanged || (r.size && (r.size[0] !== b.size[0] || r.size[1] !== b.size[1]))
    || b.settings.some(s => s.key in r.settings && r.settings[s.key] !== s.value) || b.loras.some(l => l.key in r.loras && r.loras[l.key] !== l.on);
}
// what was last queued: closing after that loses nothing
function sentKey() { const { model, workflow, prompt, size, settings, loras } = req(); return JSON.stringify({ model, workflow, prompt, size, settings, loras }); }
function syncSame() {
  const same = $('#g_same');
  if (!same || G.seedPicked) return;
  if (changed()) same.checked = true; else $('#g_rnd').checked = true;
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
// a hand edit: kept when the model or workflow changes
function touch(el) {
  const k = el.id === 'g_w' || el.id === 'g_h' ? 'size' : el.dataset.set ? 'set:' + el.dataset.set : el.dataset.lora ? 'lora:' + el.dataset.lora : '';
  if (k) G.touched.add(k);
}
body.addEventListener('change', async e => {
  touch(e.target);
  // another model may mean another family and workflow; away from the image's own workflow, stay away
  if (e.target.id === 'g_model') return openGen(G.src, e.target.value, G.t.workflow.startsWith('file:') ? G.t.workflow : '', G.t.workflow !== 'own', 'g_model');
  if (e.target.id === 'g_wf') return openGen(G.src, val('g_model'), e.target.value, false, 'g_wf');
  if (e.target.name === 'gseed') G.seedPicked = true;
  if (e.target.matches('.seeds input[type=number],.seeds input[type=text]')) return;
  syncSame();
  if (!e.target.matches('input[type=number],input[type=text],textarea')) planSoon();  // text fields already re-planned on input; a re-plan on blur would race the Queue click
});
body.addEventListener('click', async e => {
  if (e.target.id === 'g_open') { e.stopPropagation(); return openWorkflow(e.target); }
  if (e.target.id === 'g_shelve') {
    try { const r = await jput('/api/workflows/shelve', { path: G.t.workflow.slice(5), family: G.t.family }); toast(`Added to ${G.t.family_label}`); return openGen(G.src, val('g_model'), r.name); }
    catch (err) { return toast(errText(err)); }
  }
  const go = e.target.closest('[data-tab-go]'); if (!go) return;
  e.preventDefault(); if (askClose()) showTab(go.dataset.tabGo);
});
body.addEventListener('input', e => { touch(e.target); if (e.target.matches('input[type=number],input[type=text],textarea')) { if (!e.target.closest('.seeds')) syncSame(); planSoon(); } });
body.addEventListener('focusin', e => {  // typing in a seed field picks its option
  const l = e.target.closest('.seeds label'), radio = l?.querySelector('[type=radio]');
  if (radio && e.target !== radio && !radio.checked) { radio.checked = true; G.seedPicked = true; planSoon(); }
});
export function closeGen() { G.ctl?.abort(); clearTimeout(planT); $('#gen').classList.remove('open'); }
// closing by hand: changes made (prompt, model, settings...) are lost, so ask first. True when it closed.
export function askClose() {
  if (G.t && G.base && genOpen() && changed() && sentKey() !== G.sent && !confirm('Discard your changes?')) return false;
  closeGen();
  return true;
}
$('#gcancel').onclick = askClose;
closeOutside($('#gen'), askClose);
$('#gsend').onclick = e => send(e.shiftKey);  // Shift: at the top, like ComfyUI's own Queue button

// like ComfyUI: Ctrl+Enter queues at the end, Shift+Enter (or Ctrl+Shift+Enter) at the top. Focus stays
// where it is, so: pick the next model, queue again. Pressed while another model loads, it queues that one.
$('#gen').addEventListener('keydown', e => {
  if (e.key !== 'Enter' || !(e.ctrlKey || e.metaKey || e.shiftKey) || e.target.closest('#dlg')) return;
  e.preventDefault();
  send(e.shiftKey);
});

async function send(front) {
  if (G.loading) { G.pending = front; return; }
  if (!G.t || G.t.problem || G.t.missing.length || !G.t.comfy.ok || G.sending) return;
  G.sending = true;
  $('#gsend').disabled = true;
  const key = sentKey();  // as sent, even if edited while it goes
  try {
    const r = await jpost('/api/gen/submit', { ...req(), front });
    if (r.error && !r.sent) { fail(r.error); $('#gsend').disabled = false; return; }  // (finally: not sending)
    G.sent = key;  // queued now or already there: nothing to lose
    const skipped = r.skipped_existing + r.skipped_queued;  // the window stays open for the next variation
    toast(`Queued ${r.sent} job${r.sent === 1 ? '' : 's'}${front ? ' at the top' : ''}${skipped ? `, skipped ${skipped}` : ''}${r.error ? `. Stopped early: ${r.error}` : ''}`);
    autoOpenPreview(); pollComfy(); plan();
  } catch (e) { fail(e); $('#gsend').disabled = false; }
  finally { G.sending = false; }
}
