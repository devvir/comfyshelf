// The sidebar: filter values, file-manager selection, search.
import { $, $$, esc, num, fresh, toast, aliasHtml } from './util.js';
import { st, save, filterParams, SHORT, FIELDS, LABELS } from './state.js';
import { loadImages } from './gallery/view.js';
import { editAlias, findPrompt, catOpen } from './aliases.js';
import { showCtx } from './menu.js';
import { openGen } from './gen.js';
import { openModal, modal, drawModalList } from './modal.js';

const promptLabel = o => o.exact ? `<span class="lbl">${aliasHtml(o.alias)}</span> <span class="hs">#${esc(o.label)}</span><span class="tag" style="color:var(--acc2);border-color:#1d4a63">exact</span>`
  : o.alias ? `<span class="lbl">${esc(o.label)}</span>` : `<span class="lbl">#${esc(o.label)}</span><span class="tag">unnamed</span>`;
const isOn = (k, v) => (st.f[k] || []).map(String).includes(String(v));

// a category: selects all its names; its button lists them (sidebar) or shows them below (the All list)
const partly = o => !isOn('prompt', o.value) && o.children.some(ch => isOn('prompt', ch.value));
function catHtml(o, wide) {
  const shown = wide && (catOpen.has(o.alias) || $('#msearch').value.trim());
  return `<div class="pitem pcat${isOn('prompt', o.value) ? ' on' : ''}${partly(o) ? ' part' : ''}" role="button" tabindex="0" data-k="prompt" data-v="${esc(o.value)}"
    title="All of “${esc(o.label)}”&#10;&#10;Double-click or F2: rename the category"><span class="lbl">${esc(o.label)}</span><span class="tag">${o.children.length} names</span>
    <small>${o.count}</small><button class="catbtn" data-cat="${esc(o.alias)}" title="Its names" aria-label="Names in ${esc(o.label)}">${wide ? (shown ? '▾' : '▸') : '▾'}</button></div>${
    shown ? `<div class="pchildren">${o.children.map(ch => itemHtml('prompt', { ...ch, label: ch.alias.slice(o.alias.length + 1) }, true)).join('')}</div>` : ''}`;
}

export function itemHtml(k, o, wide) {
  if (k === 'prompt' && o.category) return catHtml(o, wide);
  const on = isOn(k, o.value) ? ' on' : '';
  if (k === 'prompt') return `<div class="pitem${on}${o.alias ? '' : ' unnamed'}" role="button" tabindex="0" data-k="prompt" data-v="${esc(o.value)}"
    title="${esc(o.text)}${o.negative ? '&#10;Negative: ' + esc(o.negative) : ''}&#10;&#10;Double-click or F2: name it">${promptLabel(o)} <small>${o.count}${o.members > 1 ? ` · ${o.members} prompts` : ''}</small>
    <div class="tx">${esc(o.text)}</div>${wide && o.negative ? `<div class="neg">− ${esc(o.negative)}${o.members > 1 ? ` (and ${o.members - 1} more)` : ''}</div>` : ''}</div>`;
  return `<div class="chip${on}" role="button" tabindex="0" data-k="${k}" data-v="${esc(o.value)}">${esc(o.label || num(o.value))}<small>${o.count}</small></div>`;
}

export async function loadFacets() {
  const F = await fresh('facets', '/api/facets?' + filterParams());
  if (!F) return;
  st.facets = F;
  const cats = [...new Set(F.aliases.filter(a => a.includes('/')).map(a => a.split('/')[0] + '/'))];  // typing a category's start offers it
  $('#aliaslist').innerHTML = [...cats, ...F.aliases].map(a => `<option value="${esc(a)}">`).join('');
  // a selected value without images left (deleted, renamed elsewhere) would only give an empty gallery: drop it
  const pruned = [];
  for (const [k, vals] of Object.entries(st.f)) {
    if (!F[k]) continue;
    const have = new Set(F[k].items.flatMap(o => [o, ...(o.children || [])]).map(o => String(o.value)));  // a category's names too
    const keep = vals.filter(v => have.has(String(v)));
    if (keep.length < vals.length) { pruned.push(LABELS[k]); if (keep.length) st.f[k] = keep; else delete st.f[k]; }
  }
  drawFilters();
  if (pruned.length) { save(); toast(`${pruned.join(', ')} filter updated: nothing left in it`); loadImages(); }
}

const seedsOk = v => /^\s*(\d+\s*(-\s*\d+\s*)?)?(,\s*(\d+\s*(-\s*\d+\s*)?)?)*$/.test(v);

function section(k) {
  const F = st.facets, f = F[k] || { items: [], total: 0 };
  const more = k === 'seed'  // seeds: the most used, and any others typed
    ? `<input id="seedspec" class="${seedsOk(st.seeds) ? '' : 'bad'}" placeholder="2-8,100,2300-2400" title="Seeds and ranges" value="${esc(st.seeds)}">`
    : f.total > (SHORT[k] ?? Infinity) ? `<button class="more" data-more="${k}">All ${f.total}, search...</button>` : '';
  const todo = k === 'prompt' && F.unnamed ? `<a class="todo" data-unnamed title="Prompts without an alias">${F.unnamed} unnamed</a>` : '';
  const by = k === 'stars' ? `<span class="seg mini">${[['', 'all'], ['me', 'mine'], ['auto', 'auto']].map(([v, l]) =>
    `<button data-starsby="${v}" aria-pressed="${(st.starsby || '') === v}" title="${{ '': 'Yours, else predicted', me: 'Yours only', auto: 'Predicted only' }[v]}">${l}</button>`).join('')}</span>` : '';
  const sc = F.scores, scoring = k === 'stars' && sc && (sc.status || sc.done < sc.of)
    ? `<small class="scoring" title="${esc(sc.status)}">${sc.status.startsWith('error') ? 'Scoring failed' : sc.status ? 'Scorer loading…' : `Scored ${sc.done}/${sc.of}`}</small>` : '';
  return `<h3>${LABELS[k]} ${todo}${by}<span class="sp"></span><a data-clear="${k}">clear</a></h3><div class="${k === 'prompt' ? 'plist' : 'chips'}" data-list="${k}">${f.items.map(o => itemHtml(k, o)).join('') || '<small style="color:var(--muted)">nothing yet</small>'}</div>${scoring}${more}`;
}

export function drawFilters() {
  const F = st.facets; if (!F) return;
  let h = `<input id="q" placeholder="Search prompt, path or #hash" value="${esc(st.q)}" style="width:100%">` + section('prompt');
  for (const [k] of FIELDS) h += section(k);
  h += `<h3>Images</h3><div class="chips">${[['with', 'with metadata'], ['without', 'without'], ['', 'all']].map(([v, l]) =>
      `<button class="chip ${st.meta === v ? 'on' : ''}" data-meta="${v}">${l}</button>`).join('')}</div>
    <p class="hint">${F.counts.total || 0} images, ${F.counts.with_meta || 0} with metadata${F.counts.missing ? `, ${F.counts.missing} missing` : ''}</p>`;
  const sc = $('#filters').scrollTop, a = document.activeElement, typing = a?.id && $('#filters').contains(a) && a.matches('input')
    ? { id: a.id, v: a.value, s: a.selectionStart, e: a.selectionEnd } : null;
  $('#filters').innerHTML = h;
  $('#filters').scrollTop = sc;
  if (typing) {  // a redraw while typing keeps what's typed, and where
    const el = $('#' + typing.id); el.value = typing.v; el.focus(); el.setSelectionRange(typing.s, typing.e);
    if (el.id === 'seedspec') el.classList.toggle('bad', !seedsOk(el.value));
  }
}

function markSel(k) {
  $$(`[data-list="${k}"] [data-v]`).forEach(x => {
    x.classList.toggle('on', isOn(k, x.dataset.v));
    if (x.classList.contains('pcat')) x.classList.toggle('part', partly(findPrompt(x.dataset.v)));
  });
  if (modal.key === k) $('#mcount').textContent = `${(st.f[k] || []).length} selected`;
}
export function setSel(k, vals) {
  if (vals.length) st.f[k] = vals.map(String); else delete st.f[k];
  save(); markSel(k); loadImages();
}
// replace filters wholesale (from menus and the side panel)
export function setFilters(f, q = st.q) {
  st.f = f; st.q = q; save(); loadFacets(); loadImages();
}

// file-manager selection: click = only this (again: none), ctrl = toggle, shift = range from the last click
export const anchor = {};
const picks = [];  // the last two clicks, so a double-click can undo their selection changes
function pick(e, el) {
  const k = el.dataset.k, v = el.dataset.v;
  const order = [...el.closest('[data-list]').querySelectorAll('[data-v]')].map(x => x.dataset.v);
  const add = e.ctrlKey || e.metaKey;
  let sel = new Set((st.f[k] || []).map(String));
  if (e.shiftKey && anchor[k] != null && order.includes(anchor[k])) {
    const a = order.indexOf(anchor[k]), b = order.indexOf(v);
    if (!add) sel = new Set();
    order.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(x => sel.add(x));
  } else if (add) { sel.has(v) ? sel.delete(v) : sel.add(v); anchor[k] = v; }
  else { sel = sel.size === 1 && sel.has(v) ? new Set() : new Set([v]); anchor[k] = v; }
  picks.push({ k, before: [...(st.f[k] || [])], t: performance.now() }); picks.splice(0, picks.length - 2);
  setSel(k, [...sel]);
}

const inLists = t => t.closest('#filters, #modal');

// a category's names: a short list to pick from in the sidebar; shown below it in the All list
function catNames(btn) {
  const o = findPrompt('cat:' + btn.dataset.cat);
  if (!o) return;
  if (btn.closest('#modal')) { catOpen.has(o.alias) ? catOpen.delete(o.alias) : catOpen.add(o.alias); return drawModalList(); }
  const r = btn.getBoundingClientRect(), only = v => () => { anchor.prompt = v; setSel('prompt', [v]); };
  showCtx(r.left, r.bottom + 4, [{ label: `All ${o.label} · ${o.count}`, on: isOn('prompt', o.value), run: only(o.value) }, '-',
    ...o.children.map(ch => ({ label: `${ch.alias.slice(o.alias.length + 1)} · ${ch.count}`, on: isOn('prompt', ch.value), title: ch.text, run: only(ch.value) }))]);
}
document.addEventListener('mousedown', e => { if (e.shiftKey && e.target.closest('[data-list] [data-v], .card')) e.preventDefault(); });
document.addEventListener('click', e => {
  if (!inLists(e.target) || e.target.closest('input')) return;
  const cb = e.target.closest('.catbtn');
  if (cb) return catNames(cb);
  const it = e.target.closest('[data-list] [data-v]');
  if (it) return pick(e, it);
  const c = e.target.closest('[data-clear]');
  if (c) {
    delete anchor[c.dataset.clear];
    if (c.dataset.clear === 'seed' && st.seeds) { st.seeds = ''; $('#seedspec').value = ''; $('#seedspec').classList.remove('bad'); }
    return setSel(c.dataset.clear, []);
  }
  const m = e.target.closest('[data-more]');
  if (m) return openModal(m.dataset.more, false);
  if (e.target.closest('[data-unnamed]')) return openModal('prompt', true);
  const sb = e.target.closest('[data-starsby]');
  if (sb) { st.starsby = sb.dataset.starsby; save(); loadFacets(); return loadImages(); }
  const mt = e.target.closest('[data-meta]');
  if (mt) { st.meta = mt.dataset.meta; save(); drawFilters(); loadImages(); }
});
document.addEventListener('keydown', e => {
  const it = e.target.closest?.('[data-list] [data-v]');
  if (it && !e.target.matches('input') && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick(e, it); }
  if (it && e.key === 'F2' && it.dataset.k === 'prompt') editAlias(it);
});
document.addEventListener('dblclick', e => {
  const it = e.target.closest('[data-list="prompt"] [data-v]');
  if (!it || e.target.closest('input')) return;
  const recent = picks.filter(p => p.k === 'prompt' && performance.now() - p.t < 700);
  if (recent.length) setSel('prompt', recent[0].before);  // double-click names the prompt, it doesn't toggle the filter
  picks.length = 0;
  editAlias(it);
});
let qt;
$('#filters').addEventListener('input', e => {
  const el = e.target;
  if (el.id === 'seedspec') {  // applied as typed, once it reads as seeds and ranges
    const ok = seedsOk(el.value);
    el.classList.toggle('bad', !ok);
    if (ok) { clearTimeout(qt); qt = setTimeout(() => { st.seeds = el.value.replace(/\s+/g, '').replace(/,+$/, ''); save(); loadImages(); }, 300); }
    return;
  }
  if (el.id !== 'q') return;
  clearTimeout(qt); qt = setTimeout(() => { st.q = el.value.trim(); save(); loadImages(); }, 300);
});

// right-click on a prompt in the lists
document.addEventListener('contextmenu', e => {
  const it = e.target.closest('[data-list="prompt"] [data-v]');
  if (!it || !inLists(e.target)) return;
  e.preventDefault();
  const o = findPrompt(it.dataset.v); if (!o) return;
  showCtx(e.clientX, e.clientY, [{ h: o.alias ? `Prompt group “${o.alias}”` : `Prompt #${o.label}` },
    { label: 'New task from its newest image...', run: () => openGen({ prompt: o.value }) },
    { label: o.alias ? 'Rename...' : 'Name...', run: () => editAlias(it) },
    { label: 'Show only this', run: () => { delete anchor.prompt; setSel('prompt', [o.value]); } }]);
});
