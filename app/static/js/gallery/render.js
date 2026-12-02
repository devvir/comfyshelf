// HTML of the gallery: cards, the plain grid, the compare matrix, the pager.
import { esc, num, aliasHtml } from '../util.js';
import { st, AXES } from '../state.js';

export const axisLabel = a => (AXES.find(([v]) => v === a) || [a, a])[1];

// the value of one compare axis, as shown
export const valueOf = (it, a) => a === 'prompt' ? (it.prompt_hash ? `#${it.prompt_hash.slice(0, 8)}${it.prompt_alias ? ' ' + it.prompt_alias : ''}` : 'no prompt')
  : a === 'model' ? (it.model_alias || it.model || 'NA')
  : a === 'lora' ? (it.loras.map(l => l.alias || l.name).join(' + ') || 'no LoRA')
  : num(it[a]);
const numeric = a => ['cfg', 'steps', 'seed'].includes(a);
const sortValues = (vals, a) => numeric(a) ? vals.sort((p, q) => parseFloat(p) - parseFloat(q)) : vals.sort((p, q) => p.localeCompare(q, undefined, { sensitivity: 'base', numeric: true }));
const distinct = (items, a) => sortValues([...new Set(items.map(i => valueOf(i, a)))], a);

export const promptTag = it => it.prompt_alias ? `<span class="al">${aliasHtml(it.prompt_alias)}</span>` : `<span class="hs">#${esc((it.prompt_hash || '').slice(0, 8))}</span>`;

export const stars = n => n ? '★'.repeat(n) : '';

export function card(it) {
  const i = st.items.indexOf(it);
  const loras = it.loras.map(l => l.alias || l.name).join('+');
  const ar = it.width && it.height ? `--ar:${it.width}/${it.height}` : '';
  return `<div class="card${it.id === st.selId ? ' sel' : ''}${st.picked.has(it.id) ? ' picked' : ''}" data-i="${i}" style="${ar}" draggable="true"><img loading="lazy" src="${it.thumb}" alt="" draggable="false"><span class="stars${it.stars ? '' : ' auto'}">${stars(it.stars || it.auto)}</span>
    <div class="cap">${it.has_meta ? `<div class="p">${promptTag(it)} · ${esc(it.model_alias || it.model)}${loras ? ' | ' + esc(loras) : ''}</div>
    S=${num(it.steps)} Z=${num(it.seed)} CFG=${num(it.cfg)}<br>${esc(it.sampler)} | ${esc(it.scheduler)}` : `<div class="e">${esc(it.parse_error || 'no metadata')}</div>${esc(it.path)}`}</div></div>`;
}

export const grid = items => `<div class="grid">${items.map(card).join('')}</div>`;

// one titled grid per value of a
export const groups = (items, a) => distinct(items, a).map(v => {
  const its = items.filter(i => valueOf(i, a) === v);
  return `<div class="group">${esc(axisLabel(a))} ${esc(v)} <small>${its.length}</small></div>${grid(its)}`;
}).join('');

// X values as rows, Y values as columns; without Y, one group per X value
export function compare(items, x, y) {
  const R = distinct(items, x);
  if (!y) return groups(items, x);
  const C = distinct(items, y);
  return `<table class="matrix"><tr><th>${esc(axisLabel(x))} \\ ${esc(axisLabel(y))}</th>${C.map(c => `<th>${esc(c)}</th>`).join('')}</tr>` +
    R.map(r => `<tr><th class="r">${esc(r)}</th>${C.map(c =>
      `<td><div class="cell">${items.filter(i => valueOf(i, x) === r && valueOf(i, y) === c).map(card).join('')}</div></td>`).join('')}</tr>`).join('') + '</table>';
}

export const pageSize = () => st.mode === 'compare' ? 1000 : 200;
export function pager() {
  const size = pageSize(), pages = Math.max(1, Math.ceil(st.total / size));
  if (pages < 2) return '';
  const a = st.page * size + 1, b = Math.min(st.total, a + size - 1);
  return `<span class="pager"><button data-page="-1" ${st.page ? '' : 'disabled'} aria-label="Previous page">‹</button>page ${st.page + 1} of ${pages} <small>(${a}–${b})</small><button data-page="1" ${st.page + 1 < pages ? '' : 'disabled'} aria-label="Next page">›</button></span>`;
}
