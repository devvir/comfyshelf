// Cards: selection (like a file manager), the context menu, actions, and moving between cards.
import { $, $$, api, jpost, num, toast, copy, errText, forComfy } from '../util.js';
import { stars } from './render.js';
import { st } from '../state.js';
import { showCtx } from '../menu.js';
import { setFilters, loadFacets } from '../filters.js';
import { saveAlias, nameImages } from '../aliases.js';
import { loadImages, drawTools } from './view.js';
import { openDetail, closeDetail, detailOpen } from '../detail.js';
import { openGen } from '../gen.js';
import { openEnhance } from '../enhance.js';

export function selbarHtml() {
  const n = st.picked.size;
  return n ? `<div class="selbar"><b>${n} selected</b><button data-act="name">Name prompts...</button><button data-act="delete" class="danger">Delete...</button><button data-act="unpick">Clear selection</button></div>` : '';
}
export function markCards() {
  $$('#gal .card').forEach(c => c.classList.toggle('picked', st.picked.has(st.items[+c.dataset.i]?.id)));
  drawTools();
}

// the card next to card i: left/right in reading order (matrix rows included), up/down by position on screen
// the compare table, read like text. Each row holds lines: the first image of every cell, then the second
// ones... Left/right read along the lines, row by row; up/down read down each column (a cell's images,
// then the next row's), column by column. Only the very first and last images stop.
function inMatrix(cur, dir) {
  const pos = [];
  for (const [r, tr] of [...cur.closest('.matrix').rows].entries())
    for (const [c, td] of [...tr.cells].entries())
      td.querySelectorAll('.card').forEach((card, k) => pos.push({ card, r, c, k }));
  const across = (a, b) => a.r - b.r || a.k - b.k || a.c - b.c, down = (a, b) => a.c - b.c || a.r - b.r || a.k - b.k;
  pos.sort(dir === 'left' || dir === 'right' ? across : down);
  const n = pos.findIndex(p => p.card === cur) + (dir === 'right' || dir === 'down' ? 1 : -1);
  return +(pos[n] || pos.find(p => p.card === cur)).card.dataset.i;
}

export function neighbour(i, dir) {
  const cards = $$('#gal .card'), cur = cards.find(c => +c.dataset.i === i);
  if (!cur) return cards.length ? +cards[0].dataset.i : -1;
  if (cur.closest('.matrix')) return inMatrix(cur, dir);
  if (dir === 'left' || dir === 'right') {
    const k = cards.indexOf(cur) + (dir === 'right' ? 1 : -1);
    return cards[k] ? +cards[k].dataset.i : i;
  }
  const a = cur.getBoundingClientRect(), ax = a.left + a.width / 2, down = dir === 'down';
  const cand = cards.map(c => ({ c, r: c.getBoundingClientRect() })).filter(({ r }) => down ? r.top >= a.bottom - 2 : r.bottom <= a.top + 2);
  if (!cand.length) return i;
  const edge = down ? Math.min(...cand.map(x => x.r.top)) : Math.max(...cand.map(x => x.r.bottom));
  const row = cand.filter(({ r }) => down ? r.top < edge + a.height / 2 : r.bottom > edge - a.height / 2);  // the nearest row
  row.sort((p, q) => Math.abs(p.r.left + p.r.width / 2 - ax) - Math.abs(q.r.left + q.r.width / 2 - ax));
  return +row[0].c.dataset.i;
}

// ------------------------------------------------ the current card (outlined) and the keyboard
// what the keys act on: the selection, or else the current card
export const targets = () => st.items.filter(x => st.picked.size ? st.picked.has(x.id) : x.id === st.selId);

// the cards from a to b (indexes), in the order shown
function range(a, b) {
  const order = $$('#gal .card').map(x => +x.dataset.i), p = order.indexOf(a), q = order.indexOf(b);
  return p < 0 || q < 0 ? [st.items[b].id] : order.slice(Math.min(p, q), Math.max(p, q) + 1).map(j => st.items[j].id);
}

export function setCurrent(i) {
  st.selId = st.items[i]?.id ?? null;
  $$('#gal .card.sel').forEach(c => c.classList.remove('sel'));
  const el = $(`#gal .card[data-i="${i}"]`);
  el?.classList.add('sel'); el?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

// arrows: the next card; Shift+arrows: grow or shrink the selection from where it started. The side panel, if open, follows.
export function walk(dir, extend) {
  const i = st.items.findIndex(x => x.id === st.selId), j = neighbour(i, dir);
  if (j < 0 || j === i) return;
  if (extend) { if (st.cardAnchor == null || !st.items[st.cardAnchor]) st.cardAnchor = i < 0 ? j : i; st.picked = new Set(range(st.cardAnchor, j)); }
  else { st.cardAnchor = j; st.picked.clear(); }
  if (detailOpen()) openDetail(j); else setCurrent(j);
  markCards();
}

// the side panel's stars: click one to give that many, the same again to take them off. Predicted ones
// (outlined) until you give yours.
export function starPicker(n, auto) {
  const el = document.createElement('div');
  el.className = 'rate'; el.id = 'dstars'; el.setAttribute('role', 'group'); el.setAttribute('aria-label', 'Stars');
  el.innerHTML = [1, 2, 3, 4, 5].map(k => `<button class="${k <= n ? 'on' : !n && k <= auto ? 'auto' : ''}" data-stars="${k}"
    title="${k === n ? 'Remove stars' : k === auto && !n ? 'Confirm' : '★'.repeat(k)} (${k})">★</button>`).join('')
    + (!n && auto ? '<small>predicted</small>' : '');
  return el;
}

// 1-5: stars for the selection (or the current card); the same stars again take them off
export const rate = n => rateItems(targets(), n);
export async function rateItems(its, n) {
  if (!its.length) return;
  const to = its.every(x => x.stars === n) ? 0 : n;
  try { await jpost('/api/images/rate', { ids: its.map(x => x.id), stars: to }); } catch (e) { return toast(errText(e)); }
  for (const x of its) {
    x.stars = to;
    const b = $(`#gal .card[data-i="${st.items.indexOf(x)}"] .stars`);
    if (b) { b.textContent = stars(to || x.auto); b.classList.toggle('auto', !to); }
  }
  const d = $('#detail').dataset, shown = its.find(x => String(x.id) === d.id);
  if (detailOpen() && shown) $('#dstars')?.replaceWith(starPicker(to, shown.auto));
  if (its.length > 1) toast(to ? `${stars(to)} · ${its.length} images` : `Stars off · ${its.length} images`);
  loadFacets();  // counts only: the list stays as it is, even sorted or filtered by stars
}

// a card dragged out (onto ComfyUI: its workflow) carries the full image, named as on disk
$('#gal').addEventListener('dragstart', e => {
  const c = e.target.closest?.('.card'); if (!c) return;
  const it = st.items[+c.dataset.i], name = it.path.split(/[\\/]/).pop();
  forComfy(e, `/file/${it.id}/${encodeURIComponent(name)}`);  // no ?v=: ComfyUI would put it in the tab's name
  e.dataTransfer.effectAllowed = 'copy';
  const img = c.querySelector('img'); if (img) e.dataTransfer.setDragImage(img, 20, 20);
});

$('#gal').addEventListener('click', e => {
  const c = e.target.closest('.card'); if (!c) return;
  const i = +c.dataset.i, id = st.items[i].id;
  if (!detailOpen()) setCurrent(i);
  if (e.shiftKey && st.cardAnchor != null) {   // range, in the order shown
    if (!(e.ctrlKey || e.metaKey)) st.picked.clear();
    range(st.cardAnchor, i).forEach(x => st.picked.add(x));
    return markCards();
  }
  st.cardAnchor = i;
  if (e.ctrlKey || e.metaKey) { st.picked.has(id) ? st.picked.delete(id) : st.picked.add(id); return markCards(); }
  if (st.picked.size) { st.picked.clear(); markCards(); }
  // a double click is New task, not also the side panel: with the panel closed, wait to see which it is
  clearTimeout(openT);
  if (detailOpen()) openDetail(i); else if (e.detail === 1) openT = setTimeout(() => openDetail(i), DBL_MS);
});
let openT;
const DBL_MS = 250;
$('#gal').addEventListener('dblclick', e => {
  const c = e.target.closest('.card'); if (!c) return;
  clearTimeout(openT);
  const it = st.items[+c.dataset.i];
  if (it?.has_meta) openGen({ image: it.id });
});
document.addEventListener('load', e => { if (e.target.tagName === 'IMG' && e.target.closest('.card')) e.target.classList.add('ok'); }, true);
document.addEventListener('error', e => { if (e.target.tagName === 'IMG' && e.target.closest('.card')) e.target.classList.add('ok'); }, true);

const only = f => () => setFilters({ ...st.f, ...f });
$('#gal').addEventListener('contextmenu', e => {
  const c = e.target.closest('.card'); if (!c) return;
  e.preventDefault();
  const it = st.items[+c.dataset.i];
  if (!st.picked.has(it.id)) { st.picked = new Set([it.id]); st.cardAnchor = +c.dataset.i; markCards(); }  // right-click on an unselected card selects it alone
  imageMenu(it, st.items.filter(x => st.picked.has(x.id)), e.clientX, e.clientY);
});

// an image's menu (a card's, or the side panel image's): it, and sel for what acts on several
export function imageMenu(it, sel, x, y) {
  const ids = sel.map(s => s.id), n = ids.length;
  const E = [];
  if (it.has_meta) {
    const h8 = it.prompt_hash.slice(0, 8);
    const many = n > 1 && ids.includes(it.id);
    E.push({ label: 'New task...', run: () => openGen({ image: it.id }) }, '-',
      { h: many ? `Enhance (${n} selected)` : 'Enhance' },
      ...Object.entries({ face: 'Face...', textures: 'Textures...' }).map(([k, label]) =>
        ({ label, title: 'Ctrl+click: queue now · Shift+click: at the top',
          run: ev => openEnhance(k, it, sel, ev?.shiftKey ? 'top' : ev?.ctrlKey || ev?.metaKey ? 'end' : null) })), '-',
      { h: 'Show only' },
      ...(it.prompt_alias?.includes('/') ? [{ label: `Category “${it.prompt_alias.split('/')[0]}”`, run: only({ prompt: ['cat:' + it.prompt_alias.split('/')[0]] }) }] : []),
      ...(it.prompt_alias ? [{ label: `Prompt group “${it.prompt_alias}”`, run: only({ prompt: ['alias:' + it.prompt_alias] }) }] : []),
      { label: `${it.prompt_alias ? 'Exact prompt' : 'Prompt'} #${h8}`, run: only({ prompt: [it.prompt_hash] }) },
      { label: `Model ${it.model_alias || it.model}`, run: only({ model: [it.model] }) },
      ...(it.loras.length ? it.loras.map(l => ({ label: `LoRA ${l.alias || l.name}`, run: only({ lora: [l.name] }) })) : [{ label: 'No LoRA', run: only({ lora: ['(none)'] }) }]),
      { label: `Seed ${it.seed}`, run: only({ seed: [String(it.seed)] }) },
      { label: `CFG ${num(it.cfg)} · steps ${it.steps}`, run: only({ cfg: [String(it.cfg)], steps: [String(it.steps)] }) },
      { label: `Sampler ${it.sampler} | ${it.scheduler}`, run: only({ sampler: [it.sampler], scheduler: [it.scheduler] }) },
      { label: 'Clear all filters', run: () => setFilters({}, '') }, '-');
    const named = sel.filter(x => x.prompt_hash), hashes = [...new Set(named.map(x => x.prompt_hash))];
    const aliases = [...new Set(named.map(x => x.prompt_alias || ''))];
    const what = hashes.length > 1 ? `${hashes.length} prompts` : 'prompt';
    E.push({ h: 'Prompt' },
      { label: aliases.length === 1 && aliases[0] ? `Rename “${aliases[0]}”...` : `Name ${what}...`, run: () => nameImages(sel) });
    if (aliases.some(Boolean)) E.push({ label: `Remove alias from ${what}`, run: async () => {
      await saveAlias(hashes, '', [...new Set(named.map(x => x.prompt_alias ? 'alias:' + x.prompt_alias : x.prompt_hash))]); toast('Alias removed'); } });
    E.push({ label: 'Copy hash', run: () => copy(it.prompt_hash, 'Hash') },
      { label: 'Copy positive prompt', run: async () => copy((await api('/api/images/' + it.id)).positive || '', 'Prompt') },
      { label: 'Copy seed', run: () => copy(it.seed, 'Seed') }, '-');
  }
  E.push({ h: n > 1 ? `${n} images` : 'Image' },
    { label: 'Open full size', run: () => window.open(it.file, '_blank', 'noopener') },
    { label: 'Copy file path', run: async () => copy((await api('/api/images/' + it.id)).full_path, 'Path') },
    { label: n > 1 ? `Delete ${n} images...` : 'Delete image...', danger: true, run: () => doAction('delete', ids) });
  showCtx(x, y, E);
}

export async function doAction(act, ids) {
  if (act === 'unpick') { st.picked.clear(); return markCards(); }
  if (act === 'clearall') return setFilters({}, '');
  if (act === 'name') return nameImages(st.items.filter(x => ids.includes(x.id)));
  if (act === 'delete') {
    if (!confirm(`Move ${ids.length} image${ids.length > 1 ? 's' : ''} to the trash folder (.trash in your images folder)?`)) return;
    // the server checks each file is still the version shown here
    const items = st.items.filter(x => ids.includes(x.id)).map(x => ({ id: x.id, v: x.v }));
    const r = await jpost('/api/images/delete', { items });
    toast(`${r.trashed} moved to ${r.trash}${r.changed ? `. ${r.changed} kept: changed since shown` : ''}`);
    st.picked.clear(); closeDetail();
    loadFacets(); loadImages(false);
  }
}
