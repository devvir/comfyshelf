// HTML of the gallery: cards, the plain grid, the compare matrix, the pager.
import { esc, num, aliasHtml } from '../util.js';
import { st, AXES } from '../state.js';

const fieldLabel = a => (AXES.find(([v]) => v === a) || [a, a])[1];
export const axisLabel = a => Array.isArray(a) ? a.map(fieldLabel).join(' + ') : fieldLabel(a);

// the value of a compare axis, as shown: one field's, or several fields' joined (each combination is one value)
export const valueOf = (it, a) => Array.isArray(a) ? a.map(f => fieldValue(it, f)).join(' · ') : fieldValue(it, a);
const fieldValue = (it, a) => a === 'prompt' ? (it.prompt_hash ? `#${it.prompt_hash.slice(0, 8)}${it.prompt_alias ? ' ' + it.prompt_alias : ''}` : 'no prompt')
  : a === 'model' ? (it.model_alias || it.model || 'NA')
  : a === 'lora' ? (it.loras.map(l => l.alias || l.name).join(' + ') || 'no LoRA')
  : num(it[a]);
const numeric = a => ['cfg', 'steps', 'seed'].includes(a);
const cmpField = (a, p, q) => numeric(a) ? parseFloat(p) - parseFloat(q) : p.localeCompare(q, undefined, { sensitivity: 'base', numeric: true });
// the values present, sorted by the first field, then the second...
function distinct(items, a) {
  const fs = Array.isArray(a) ? a : [a], seen = new Map();
  for (const i of items) { const v = valueOf(i, a); if (!seen.has(v)) seen.set(v, fs.map(f => fieldValue(i, f))); }
  return [...seen].sort(([, p], [, q]) => { for (let k = 0; k < fs.length; k++) { const d = cmpField(fs[k], p[k], q[k]); if (d) return d; } return 0; }).map(([v]) => v);
}

export const promptTag = it => it.prompt_alias ? `<span class="al">${aliasHtml(it.prompt_alias)}</span>` : `<span class="hs">#${esc((it.prompt_hash || '').slice(0, 8))}</span>`;

// an item's place in st.items, without a search per card (pages have up to 1000)
let idx = { items: null, map: null };
const indexOf = it => {
  if (idx.items !== st.items) idx = { items: st.items, map: new Map(st.items.map((x, i) => [x, i])) };
  return idx.map.get(it) ?? -1;
};

export const stars = n => n ? '★'.repeat(n) : '';

export function card(it) {
  const i = indexOf(it);
  const loras = it.loras.map(l => l.alias || l.name).join('+');
  const ar = it.width && it.height ? `--ar:${it.width}/${it.height}` : '';
  return `<div class="card${it.id === st.selId ? ' sel' : ''}${st.picked.has(it.id) ? ' picked' : ''}" data-i="${i}" style="${ar}" draggable="true"><img loading="lazy" src="${it.thumb}" alt="" draggable="false"><span class="stars${it.stars ? '' : ' auto'}">${stars(it.stars || it.auto)}</span>
    <div class="cap">${it.has_meta ? `<div class="p">${promptTag(it)} · ${esc(it.model_alias || it.model)}${loras ? ' | ' + esc(loras) : ''}</div>
    S=${num(it.steps)} Z=${num(it.seed)} CFG=${num(it.cfg)}<br>${esc(it.sampler)} | ${esc(it.scheduler)}` : `<div class="e">${esc(it.parse_error || 'no metadata')}</div>${esc(it.path)}`}</div></div>`;
}

export const grid = items => `<div class="grid">${items.map(card).join('')}</div>`;

// one titled grid per value of a
// the items by value (of one axis, or of a pair joined): each item looked at once, however many groups or cells
function bucket(items, f) {
  const m = new Map();
  for (const i of items) { const k = f(i); (m.get(k) || m.set(k, []).get(k)).push(i); }
  return m;
}

export function groups(items, a) {
  const by = bucket(items, i => valueOf(i, a));
  return distinct(items, a).map(v => `<div class="group">${esc(axisLabel(a))} ${esc(v)} <small>${by.get(v).length}</small></div>${grid(by.get(v))}`).join('');
}

// X values as rows, Y values as columns; without Y, one group per X value
export function compare(items, x, y) {
  const R = distinct(items, x);
  if (!y || !y.length) return groups(items, x);
  const C = distinct(items, y), by = bucket(items, i => valueOf(i, x) + '\u0000' + valueOf(i, y));
  return `<table class="matrix"><tr><th>${esc(axisLabel(x))} \\ ${esc(axisLabel(y))}</th>${C.map(c => `<th>${esc(c)}</th>`).join('')}</tr>` +
    R.map(r => `<tr><th class="r">${esc(r)}</th>${C.map(c =>
      `<td><div class="cell">${(by.get(r + '\u0000' + c) || []).map(card).join('')}</div></td>`).join('')}</tr>`).join('') + '</table>';
}

export const pageSize = () => st.mode === 'compare' ? 1000 : 200;
export function pager() {
  const size = pageSize(), pages = Math.max(1, Math.ceil(st.total / size));
  if (pages < 2) return '';
  const a = st.page * size + 1, b = Math.min(st.total, a + size - 1);
  return `<span class="pager"><button data-page="-1" ${st.page ? '' : 'disabled'} aria-label="Previous page">‹</button>page ${st.page + 1} of ${pages} <small>(${a}–${b})</small><button data-page="1" ${st.page + 1 < pages ? '' : 'disabled'} aria-label="Next page">›</button></span>`;
}
