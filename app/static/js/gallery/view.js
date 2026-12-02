// The gallery view: loading, the toolbar (mode, compare axes, prompt navigator, sort, size) and drawing.
import { $, esc, fresh, toast, copy } from '../util.js';
import { st, save, filterParams, focus, AXES, SORTS, useAxes, keepAxes, MAX_AXES } from '../state.js';
import { navHtml, stepped, showList } from './nav.js';
import { showPicks } from '../menu.js';
import { grid, groups, compare, pager, pageSize, axisLabel } from './render.js';
import { setFilters } from '../filters.js';
import { selbarHtml, doAction } from './cards.js';

export function loadImages(resetPage = true) { if (resetPage) st.page = 0; st.picked.clear(); return fetchPage(); }

let seq = 0, blurT;
function busy(on) {
  clearTimeout(blurT);
  if (on) { $('#view').classList.add('loading'); blurT = setTimeout(() => $('#view').classList.add('blur'), 120); }  // no flicker on fast answers
  else $('#view').classList.remove('loading', 'blur');
}

export async function fetchPage(again = false) {
  const my = ++seq, cmp = st.mode === 'compare';
  const p = filterParams();
  busy(true);
  let nav = null;
  try { nav = await fresh('nav', '/api/prompt-nav?' + new URLSearchParams([...p, ['axis', cmp ? st.x.join(',') : '']])); }
  catch (e) { if (my === seq) toast('Could not load prompts: ' + e.message); }
  if (my !== seq) return;  // a newer request replaced this one: it keeps the loading state
  st.nav = (nav || []).filter(x => !cmp || x.span >= 2);
  // a prompt no longer listed falls back: gallery to All, compare to its first prompt (also the first time)
  const f = focus();
  if (f === null || (f && !st.nav.some(x => x.hash === f))) {
    st.focus[st.mode] = cmp ? (st.nav[0]?.hash || '') : '';
    const x = st.x.join();
    if (cmp && !again) { useAxes(); if (st.x.join() !== x) { save(); return fetchPage(true); } }  // that prompt's own axes (the list depends on X)
  }
  save();
  if (focus()) p.set('focus', focus());
  const size = pageSize();
  p.set('sort', st.sort); p.set('limit', size); p.set('offset', st.page * size);
  let r = null;
  try { r = await fresh('images', '/api/images?' + p); }
  catch (e) { if (my === seq) toast('Could not load images: ' + e.message); }
  if (my !== seq) return;
  busy(false);
  if (!r) return;
  st.items = r.items; st.total = r.total;
  if (st.page > 0 && st.page * pageSize() >= st.total) { st.page = Math.max(0, Math.ceil(st.total / pageSize()) - 1); return fetchPage(); }
  drawGallery();
}

const opts = (list, cur) => list.map(([v, l]) => `<option value="${v}" ${cur === v ? 'selected' : ''}>${esc(l)}</option>`).join('');

export function drawTools() {
  const cmp = st.mode === 'compare';
  $('#vtools').innerHTML = `<div class="tools">
      <span class="seg" role="group" aria-label="Mode"><button data-mode="gallery" aria-pressed="${!cmp}">Gallery</button><button data-mode="compare" aria-pressed="${cmp}">Compare</button></span>
      ${cmp ? `<span class="lbl2">Compare <button id="ax" class="axbtn" title="Up to ${MAX_AXES} fields: every combination">${esc(axisLabel(st.x))} ▾</button></span>
        <span class="lbl2">across <button id="ay" class="axbtn" title="Up to ${MAX_AXES} fields: every combination">${st.y.length ? esc(axisLabel(st.y)) : 'none'} ▾</button></span>`
      : `<label class="lbl2">Group by <select id="grp">${opts([['', 'none'], ...AXES], st.group)}</select></label>`}
      ${navHtml()}
      <span class="sp"></span>
      <b style="color:var(--ink)">${st.total}</b> images ${pager()}
      <label>Sort <select id="sort">${opts(SORTS, st.sort)}</select></label>
      <label>Size <input id="tsize" type="range" min="120" max="420" step="20" value="${st.thumb}" style="width:110px;min-height:0;padding:0"></label>
    </div>${selbarHtml()}`;
  $('#view').style.setProperty('--vtools-h', $('#vtools').offsetHeight + 'px');
}

function emptyHtml() {
  const filtered = Object.keys(st.f).length || st.q;
  const clear = filtered ? '<br><br><button data-act="clearall">Clear all filters</button>' : '';
  return `<div class="empty">No images${filtered ? ' match these filters' + clear : '. Run a scan.'}</div>`;
}

export function drawGallery() {
  drawTools();
  let body = !st.items.length ? emptyHtml() : st.mode === 'compare' ? compare(st.items, st.x, st.y)
    : st.group ? groups(st.items, st.group) : grid(st.items);
  const pg = pager();
  if (pg) body += `<div class="tools" style="justify-content:center;margin-top:18px">${pg}</div>`;
  $('#gal').innerHTML = body;
  $('#view').style.setProperty('--thumb', st.thumb + 'px');
}

export function setMode(m) { if (m === st.mode) return; st.mode = m; useAxes(); save(); loadImages(); }
export function setFocus(h) { st.focus[st.mode] = h; useAxes(); save(); $('#view').scrollTop = 0; loadImages(); }
// focus a prompt from elsewhere (the side panel); compare only lists prompts with something to compare
export function showPrompt(h) {
  if (!st.nav.some(p => p.hash === h)) return toast(st.mode === 'compare' ? `Only one ${axisLabel(st.x)} for this prompt` : 'Not in these filters');
  setFocus(h);
}

$('#view').addEventListener('change', e => {
  const t = e.target;
  if (t.id === 'sort') { st.sort = t.value; save(); loadImages(); }
  if (t.id === 'grp') { st.group = t.value; save(); drawGallery(); }
});
$('#view').addEventListener('input', e => { if (e.target.id === 'tsize') { st.thumb = +e.target.value; $('#view').style.setProperty('--thumb', st.thumb + 'px'); save(); } });
// the compare axes: X and Y each pick up to MAX_AXES fields; a field picked for one leaves the other
function pickAxes(btn) {
  const r = btn.getBoundingClientRect(), isX = btn.id === 'ax';
  showPicks(r.left, r.bottom + 4, isX ? AXES : AXES.filter(([v]) => !st.x.includes(v)), isX ? st.x : st.y, MAX_AXES, v => {
    if (isX) { st.x = v; st.y = st.y.filter(f => !v.includes(f)); } else st.y = v;
    keepAxes(); save();
    btn.textContent = (v.length ? axisLabel(v) : 'none') + ' ▾';
    clearTimeout(axT); axT = setTimeout(() => isX ? loadImages() : drawGallery(), 350);  // the span depends on X: refetch
  }, !isX);
}
let axT;

$('#view').addEventListener('click', e => {
  if (e.target.closest('.axbtn')) { e.stopPropagation(); return pickAxes(e.target.closest('.axbtn')); }  // not the click that closes menus
  const b = e.target.closest('#vtools button, #gal .tools button, #gal .empty button');
  if (!b) return;
  if (b.dataset.mode) return setMode(b.dataset.mode);
  if (b.dataset.step) return setFocus(stepped(+b.dataset.step));
  if ('navlist' in b.dataset) { e.stopPropagation(); return showList(b, setFocus); }  // the click must not reach the menu's outside-click close
  if ('allhash' in b.dataset) return setFocus('');
  if ('copyhash' in b.dataset) return copy(focus(), 'Hash');
  if ('filterhash' in b.dataset) return setFilters({ ...st.f, prompt: [focus()] });
  if (b.dataset.page) { st.page += +b.dataset.page; st.picked.clear(); $('#view').scrollTop = 0; return fetchPage(); }
  if (b.dataset.act) return doAction(b.dataset.act, [...st.picked]);
});
