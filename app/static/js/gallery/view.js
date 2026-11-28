// The gallery view: loading, the toolbar (mode, compare axes, prompt navigator, sort, size) and drawing.
import { $, esc, fresh, toast, copy } from '../util.js';
import { st, save, filterParams, AXES, SORTS } from '../state.js';
import { navHtml, stepped, showList } from './nav.js';
import { grid, compare, pager, pageSize, axisLabel } from './render.js';
import { setFilters } from '../filters.js';
import { selbarHtml, doAction } from './cards.js';

export function loadImages(resetPage = true) { if (resetPage) st.page = 0; st.picked.clear(); return fetchPage(); }

let seq = 0, blurT;
function busy(on) {
  clearTimeout(blurT);
  if (on) { $('#view').classList.add('loading'); blurT = setTimeout(() => $('#view').classList.add('blur'), 120); }  // no flicker on fast answers
  else $('#view').classList.remove('loading', 'blur');
}

export async function fetchPage() {
  const my = ++seq, cmp = st.mode === 'compare';
  const p = filterParams();
  busy(true);
  let nav = null;
  try { nav = await fresh('nav', '/api/prompt-nav?' + new URLSearchParams([...p, ['axis', cmp ? st.x : '']])); }
  catch (e) { if (my === seq) toast('Could not load prompts: ' + e.message); }
  if (my !== seq) return;  // a newer request replaced this one: it keeps the loading state
  st.nav = (nav || []).filter(x => !cmp || x.span >= 2);
  if (!st.nav.some(x => x.hash === st.focus)) st.focus = cmp ? (st.nav[0]?.hash || '') : '';
  save();
  let r = { items: [], total: 0 };
  if (!cmp || st.focus) {
    if (st.focus) p.set('focus', st.focus);
    const size = pageSize();
    p.set('sort', st.sort); p.set('limit', size); p.set('offset', st.page * size);
    try { r = await fresh('images', '/api/images?' + p); }
    catch (e) { if (my === seq) toast('Could not load images: ' + e.message); }
    if (my !== seq) return;
    if (!r) return busy(false);
  }
  busy(false);
  st.items = r.items; st.total = r.total;
  if (st.page > 0 && st.page * pageSize() >= st.total) { st.page = Math.max(0, Math.ceil(st.total / pageSize()) - 1); return fetchPage(); }
  drawGallery();
}

const opts = (list, cur) => list.map(([v, l]) => `<option value="${v}" ${cur === v ? 'selected' : ''}>${esc(l)}</option>`).join('');

export function drawTools() {
  const cmp = st.mode === 'compare';
  $('#vtools').innerHTML = `<div class="tools">
      <span class="seg" role="group" aria-label="Mode"><button data-mode="gallery" aria-pressed="${!cmp}">Gallery</button><button data-mode="compare" aria-pressed="${cmp}">Compare</button></span>
      ${cmp ? `<label class="lbl2">Compare <select id="ax">${opts(AXES, st.x)}</select></label>
        <label class="lbl2">across <select id="ay">${opts([['', '—'], ...AXES.filter(([v]) => v !== st.x)], st.y)}</select></label>` : ''}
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
  if (st.mode === 'compare' && !st.nav.length) return `<div class="empty">No prompt here has 2+ ${esc(axisLabel(st.x))} values${clear}</div>`;
  return `<div class="empty">No images${filtered ? ' match these filters' + clear : '. Run a scan.'}</div>`;
}

export function drawGallery() {
  drawTools();
  let body = !st.items.length ? emptyHtml() : st.mode === 'compare' ? compare(st.items, st.x, st.y) : grid(st.items);
  const pg = pager();
  if (pg) body += `<div class="tools" style="justify-content:center;margin-top:18px">${pg}</div>`;
  $('#gal').innerHTML = body;
  $('#view').style.setProperty('--thumb', st.thumb + 'px');
}

export function setMode(m) { if (m === st.mode) return; st.mode = m; save(); loadImages(); }
export function setFocus(h) { st.focus = h; save(); $('#view').scrollTop = 0; loadImages(); }
// focus a prompt from elsewhere (the side panel); compare only lists prompts with something to compare
export function showPrompt(h) {
  if (!st.nav.some(p => p.hash === h)) return toast(st.mode === 'compare' ? `Only one ${axisLabel(st.x)} for this prompt` : 'Not in these filters');
  setFocus(h);
}

$('#view').addEventListener('change', e => {
  const t = e.target;
  if (t.id === 'sort') { st.sort = t.value; save(); loadImages(); }
  if (t.id === 'ax') { if (t.value === st.y) st.y = st.x; st.x = t.value; save(); loadImages(); }  // the span depends on X: refetch
  if (t.id === 'ay') { st.y = t.value; save(); drawGallery(); }
});
$('#view').addEventListener('input', e => { if (e.target.id === 'tsize') { st.thumb = +e.target.value; $('#view').style.setProperty('--thumb', st.thumb + 'px'); save(); } });
$('#view').addEventListener('click', e => {
  const b = e.target.closest('#vtools button, #gal .tools button, #gal .empty button');
  if (!b) return;
  if (b.dataset.mode) return setMode(b.dataset.mode);
  if (b.dataset.step) return setFocus(stepped(+b.dataset.step));
  if ('navlist' in b.dataset) { e.stopPropagation(); return showList(b, setFocus); }  // the click must not reach the menu's outside-click close
  if ('copyhash' in b.dataset) return copy(st.focus, 'Hash');
  if ('filterhash' in b.dataset) return setFilters({ ...st.f, prompt: [st.focus] });
  if (b.dataset.page) { st.page += +b.dataset.page; st.picked.clear(); $('#view').scrollTop = 0; return fetchPage(); }
  if (b.dataset.act) return doAction(b.dataset.act, [...st.picked]);
});
