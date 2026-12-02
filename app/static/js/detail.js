// The side panel: one image (prompts and graph load only here) or the running ComfyUI task.
import { $, $$, esc, num, api, fresh, toast, copy, errText } from './util.js';
import { st } from './state.js';
import { saveAlias } from './aliases.js';
import { setFilters } from './filters.js';
import { showPrompt } from './gallery/view.js';
import { neighbour, starPicker, rateItems, imageMenu } from './gallery/cards.js';
import { openGen } from './gen.js';
import { cancelTask } from './comfy.js';
import { previewUrl } from './preview.js';
import { bindDetailHandles } from './layout.js';
import { zoomable } from './zoom.js';

const D = () => $('#detail').dataset;
export const detailOpen = () => $('#detail').classList.contains('open');
export function closeDetail() { $('#detail').classList.remove('open'); }

const kvHtml = kv => `<dl class="kv">${kv.map(([k, v, tip]) => `<dt>${k}</dt><dd${tip ? ` title="${esc(tip)}"` : ''}>${esc(v)}</dd>`).join('')}</dl>`;
const settings = d => [['steps (S)', num(d.steps)], ['seed (Z)', num(d.seed)], ['cfg', num(d.cfg)], ...(d.guidance != null ? [['guidance', num(d.guidance)]] : []),
  ...(d.shift != null ? [['shift', num(d.shift)]] : []), ['sampler', d.sampler], ['scheduler', d.scheduler], ['denoise', num(d.denoise)]];
const hashRow = (h, alias) => `<div class="row"><button class="hashbtn hs" id="phash" title="Show this prompt">#${esc(h.slice(0, 8))}</button><button class="icon" id="pcopy" title="Copy hash">⧉</button>${alias ? `<span class="al">${esc(alias)}</span>` : '<span class="tag">unnamed</span>'}</div>`;
const shell = (img, nav, meta) => `<div class="edge" role="separator" aria-label="Resize panel" tabindex="0" title="Drag to resize, double-click to reset"></div>
  <div class="img">${img}<div class="nav">${nav}<button data-nav="close" title="Close (Esc)">Close</button></div></div>
  <div class="split" role="separator" aria-label="Resize details" tabindex="0" title="Drag to resize, double-click to reset"></div><div class="meta">${meta}</div>`;

function show(html, data) {
  $('#detail').innerHTML = html;
  Object.assign(D(), { task: '', id: '', h: '', alias: '', ...data });
  $('#detail').classList.add('open');
  bindDetailHandles();
  zoomable($('#detail .img'));
  $('#detail .img').oncontextmenu = e => {  // the same menu as its card, for this image alone
    const it = st.items.find(x => String(x.id) === D().id);
    if (it) { e.preventDefault(); imageMenu(it, [it], e.clientX, e.clientY); }
  };
}
export const detailZoom = () => $('#detail.open .img')?._zoom;

export async function openDetail(i) {
  const it = st.items[i]; if (!it) return;
  st.selId = it.id;
  $$('#gal .card.sel').forEach(c => c.classList.remove('sel'));
  const el = $(`#gal .card[data-i="${i}"]`);
  el?.classList.add('sel'); el?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  const d = await fresh('detail', '/api/images/' + it.id);
  if (!d) return;
  const kv = [['family', d.family_label || '—'], ...settings(d),
    ['score', d.aesthetic == null ? 'not yet' : `${d.aesthetic.toFixed(2)}${d.match == null ? '' : ` · match ${d.match.toFixed(1)}`}`, 'Aesthetic (about 1-10) · prompt match'], ['model', d.model_alias || d.model || '—', d.model_alias ? d.model : ''],  // the file name on hover
    ['loras', d.loras.map(l => `${l.alias || l.name} (${num(l.strength)})`).join('\n') || '—', d.loras.some(l => l.alias) ? d.loras.map(l => l.name).join('\n') : ''],
    ['size', `${d.width}×${d.height}, ${(d.size / 1048576).toFixed(1)} MB`], ['file', d.path], ['sorted as', d.target || '—'], ['sha256', d.sha256.slice(0, 16) + '…']];
  show(shell(`<img src="${d.file}" alt="">`, '<button data-nav="left" title="Previous (←)">←</button><button data-nav="right" title="Next (→)">→</button>',
    `<div id="dstars"></div>${kvHtml(kv)}
    ${d.prompt_hash ? `<h4>Prompt</h4>${hashRow(d.prompt_hash, d.prompt_alias)}
      <div class="row" style="margin-top:6px"><input id="palias" list="aliaslist" value="${esc(d.prompt_alias || '')}" placeholder="alias (folder name)"><button id="psave">Save</button></div>` : ''}
    <h4>Positive</h4><div class="txt">${esc(d.positive || d.parse_error || '—')}</div>
    <h4>Negative</h4><div class="txt">${esc(d.negative || '—')}</div>
    <div class="row" style="flex-wrap:wrap"><button id="gennew" class="primary" ${d.has_meta ? '' : 'disabled'} title="Or double-click the image">New task...</button>
      ${d.prompt_hash ? '<button id="sameprompt">Filter by this prompt</button>' : ''}${d.prompt_alias ? `<button id="samealias">Filter by “${esc(d.prompt_alias)}”</button>` : ''}
      <a href="${d.file}" target="_blank" rel="noopener" style="color:var(--acc2)">Full size</a></div>
    <details id="graphbox"><summary style="cursor:pointer;color:var(--muted);margin-top:14px">Full graph (${d.graph_nodes} nodes)</summary><div class="txt" id="graphtxt">loading…</div></details>`),
    { id: String(d.id), h: d.prompt_hash || '', alias: d.prompt_alias || '' });
  $('#dstars').replaceWith(starPicker(it.stars, it.auto));
  $('#graphbox').addEventListener('toggle', async ev => {
    if (!ev.target.open || ev.target.dataset.done) return;
    ev.target.dataset.done = 1;
    $('#graphtxt').textContent = JSON.stringify(await api(`/api/images/${d.id}/graph`), null, 1);
  });
}

// the running task, with its settings, before it has an image
export async function openTaskDetail(id) {
  if (!id) return toast('Nothing running');
  let t; try { t = await api('/api/comfy/task/' + encodeURIComponent(id)); } catch (e) { return toast(errText(e)); }
  const kv = [['family', t.family_label], ...settings(t), ['model', t.model], ['loras', t.loras.map(l => `${l.name} (${num(l.strength)})`).join('\n') || '—'],
    ['size', t.size || '—'], ['task', id.slice(0, 8)]];
  show(shell(`<img id="taskimg" src="${previewUrl()}" alt="Running task preview">`, '',
    `<h4 style="margin-top:0">Running in ComfyUI</h4>${kvHtml(kv)}
    ${t.prompt_hash ? `<h4>Prompt</h4>${hashRow(t.prompt_hash, t.prompt_alias)}` : ''}
    <h4>Positive</h4><div class="txt">${esc(t.positive)}</div><h4>Negative</h4><div class="txt">${esc(t.negative || '—')}</div>
    <div class="row" style="flex-wrap:wrap"><button id="gennew" class="primary">New task...</button><button id="canceltask" class="danger">Cancel task</button></div>`),
    { task: id, h: t.prompt_hash || '', alias: t.prompt_alias || '' });
}

// move the selection: left/right/up/down
export function step(dir) {
  const i = st.items.findIndex(x => x.id === st.selId);
  const j = neighbour(i, dir);
  if (j >= 0 && j !== i) openDetail(j);
}

$('#detail').addEventListener('dblclick', e => {
  if (!e.target.closest('.img') || e.target.closest('.nav')) return;  // the image, or its box while panning
  if (D().task) openGen({ task: D().task }); else if (D().id) openGen({ image: +D().id });
});
$('#detail').addEventListener('click', async e => {
  const sb = e.target.closest('[data-stars]');
  if (sb) return rateItems(st.items.filter(x => String(x.id) === D().id), +sb.dataset.stars);
  const n = e.target.closest('[data-nav]');
  if (n) return n.dataset.nav === 'close' ? closeDetail() : step(n.dataset.nav);
  const d = D(), id = e.target.closest('button')?.id;
  if (id === 'psave') { const old = d.alias ? 'alias:' + d.alias : d.h; await saveAlias([d.h], $('#palias').value.trim(), [old]); e.target.textContent = 'Saved'; }
  if (id === 'phash') return showPrompt(d.h);
  if (id === 'pcopy') return copy(d.h, 'Hash');
  if (id === 'gennew') return d.task ? openGen({ task: d.task }) : openGen({ image: +d.id });
  if (id === 'canceltask') return cancelTask(d.task);
  if (id === 'samealias') return setFilters({ ...st.f, prompt: ['alias:' + d.alias] });
  if (id === 'sameprompt') return setFilters({ ...st.f, prompt: [d.h] });
});
