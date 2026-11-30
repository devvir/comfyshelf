// Cards: selection (like a file manager), the context menu, actions, and moving between cards.
import { $, $$, api, jpost, num, toast, copy } from '../util.js';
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
export function neighbour(i, dir) {
  const cards = $$('#gal .card'), cur = cards.find(c => +c.dataset.i === i);
  if (!cur) return cards.length ? +cards[0].dataset.i : -1;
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

$('#gal').addEventListener('click', e => {
  const c = e.target.closest('.card'); if (!c) return;
  const i = +c.dataset.i, id = st.items[i].id;
  if (e.shiftKey && st.cardAnchor != null) {   // range, in the order shown
    if (!(e.ctrlKey || e.metaKey)) st.picked.clear();
    const order = $$('#gal .card').map(x => +x.dataset.i), a = order.indexOf(st.cardAnchor), b = order.indexOf(i);
    order.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(j => st.picked.add(st.items[j].id));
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
  const ids = [...st.picked], n = ids.length, sel = st.items.filter(x => st.picked.has(x.id));
  const E = [];
  if (it.has_meta) {
    const h8 = it.prompt_hash.slice(0, 8);
    E.push({ label: 'New task...', run: () => openGen({ image: it.id }) }, '-',
      { h: 'Show only' },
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
  showCtx(e.clientX, e.clientY, E);
});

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
