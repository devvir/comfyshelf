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

export function selbarHtml() {
  const n = st.picked.size;
  return n ? `<div class="selbar"><b>${n} selected</b><button data-act="name">Name prompts...</button><button data-act="delete" class="danger">Delete...</button><button data-act="unpick">Clear selection</button></div>` : '';
}
export function markCards() {
  $$('#gal .card').forEach(c => c.classList.toggle('picked', st.picked.has(st.items[+c.dataset.i]?.id)));
  drawTools();
}

// the card next to card i: left/right in reading order (matrix rows included), up/down by position on screen
// the compare table, like a spreadsheet read row by row: left/right go to the next column with images
// (the same place in the cell, or its last), and past the row's end on to the next row's first (or the
// previous row's last); up/down go through the cell, then down/up the column, and past its end on to the
// next column's top (or the previous column's bottom). Only the very first and last images stop.
function inMatrix(cur, dir) {
  const td = cur.closest('td'), tr = td.parentElement, rows = [...tr.parentElement.children].filter(r => r.querySelector('td'));
  const col = [...tr.children].indexOf(td), ncols = tr.children.length;
  const own = [...td.querySelectorAll('.card')], k = own.indexOf(cur), at = c => +c.dataset.i;
  const cards = (r, c) => [...(r.children[c]?.querySelectorAll('.card') || [])];
  if (dir === 'left' || dir === 'right') {
    const d = dir === 'right' ? 1 : -1;
    for (let ri = rows.indexOf(tr), c = col + d; rows[ri]; ri += d, c = d > 0 ? 1 : ncols - 1) {  // this row, then the next ones
      for (; c >= 1 && c < ncols; c += d) {
        const cs = cards(rows[ri], c);
        if (cs.length) return at(cs[Math.min(k, cs.length - 1)]);
      }
    }
    return at(cur);
  }
  const down = dir === 'down', d = down ? 1 : -1;
  if (own[k + d]) return at(own[k + d]);
  for (let c = col, ri = rows.indexOf(tr) + d; c >= 1 && c < ncols; c += d, ri = down ? 0 : rows.length - 1) {  // this column, then the next ones
    for (; ri >= 0 && ri < rows.length; ri += d) {
      const cs = cards(rows[ri], c);
      if (cs.length) return at(down ? cs[0] : cs[cs.length - 1]);
    }
  }
  return at(cur);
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
    E.push({ label: 'New task...', run: () => openGen({ image: it.id }) }, '-',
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
