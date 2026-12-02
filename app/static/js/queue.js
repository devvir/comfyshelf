// The Queue tab: ComfyUI's queue, whoever queued the jobs. Select like files, move (buttons, menu, drag),
// cancel, filter, group, remove duplicates; when each job should start; the finished ones below.
import { $, $$, esc, api, jpost, toast, errText, forComfy, jobWorkflowUrl, aliasHtml } from './util.js';
import { st, save } from './state.js';
import { showCtx } from './menu.js';
import { openGen } from './gen.js';
import { aliasDialog } from './aliases.js';

const Q = { data: null, sel: new Set(), anchor: null, focus: null, open: new Set(), dragging: false, busy: false, offset: 0 };
const PAGE = 100;
let pollT, filterT;
const SORTS = [['', 'queue'], ['prompt', 'prompt'], ['model', 'model'], ['loras', 'LoRAs'], ['size', 'size'], ['settings', 'settings'], ['seed', 'seed'], ['takes', 'time']];
const GROUPS = [['', 'none'], ['prompt', 'prompt'], ['model', 'model'], ['family', 'family'], ['loras', 'LoRAs'], ['source', 'source']];

// ---------------------------------------------------------------- formatting
const dur = s => s == null ? '?' : s < 60 ? `${Math.round(s)} s` : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${String(Math.round(s % 3600 / 60)).padStart(2, '0')}`;
const clock = t => {
  const d = new Date(t * 1000), now = new Date();
  const hm = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === now.toDateString() ? hm : `${d.toLocaleDateString([], { weekday: 'short' })} ${hm}`;
};
const promptOf = j => j.prompt_alias || j.positive || '';
const lorasOf = j => (j.loras || []).map(l => l.name + (l.strength != null && l.strength !== 1 ? ` ${l.strength}` : '')).join(', ');
const settingsOf = j => [j.steps != null && `${j.steps} steps`, j.cfg != null && `cfg ${j.cfg}`, j.sampler, j.scheduler].filter(Boolean).join(' · ');

// ---------------------------------------------------------------- drawing
export async function drawQueue() {
  clearTimeout(pollT);
  if (st.tab !== 'queue') return;
  if (!Q.dragging && !Q.busy) {
    const p = new URLSearchParams({ q: st.qq || '', group: st.qgroup || '', offset: Q.offset, limit: PAGE, sort: st.qsort || '', desc: !!st.qdesc });
    try { Q.data = await api('/api/queue?' + p); } catch (e) { $('#vtools').innerHTML = `<div class="tools warnbox">${esc(errText(e))}</div>`; }
    if (st.tab !== 'queue') return;
    if (Q.data) render();
  }
  pollT = setTimeout(drawQueue, Q.data && (Q.data.running || Q.data.pending.length) ? 2000 : 6000);
}

// a part of the tab: rewritten only when its content changes, so an open dropdown, a hover or a
// half-typed filter survive the refresh every 2 s
function put(sel, html) { const el = $(sel); if (el && el._html !== html) { el.innerHTML = html; el._html = html; } }

function skeleton() {  // built once per visit to the tab: the controls themselves never get redrawn
  if (!$('#qtools')) $('#vtools').innerHTML = `<div class="tools" id="qtools"><span id="qstat"></span><span id="qdupw"></span>
      <span class="sp"></span><span id="qpager"></span>
      <input id="qfilter" type="search" placeholder="Filter" value="${esc(st.qq || '')}" style="width:200px">
      <label title="The list's order, not the queue's">Order <select id="qsortsel">${SORTS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select></label>
      <button id="qdir" class="icon" title="Direction">▴</button>
      <label>Group by <select id="qgroup">${GROUPS.map(([v, l]) => `<option value="${v}" ${v === st.qgroup ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
    </div><div id="qsel"></div>`;
  if (!$('#qrunw')) $('#gal').innerHTML = '<div id="qrunw"></div><div id="qlistw"></div><div id="qdonew"></div>';
}

function render() {
  const d = Q.data, ids = new Set(d.ids);
  Q.offset = d.offset;
  Q.sel = new Set([...Q.sel].filter(i => ids.has(i)));  // gone (ran, cancelled) or filtered out: no longer selected
  skeleton();
  const ss = $('#qsortsel'), dir = $('#qdir');
  if (ss.value !== (st.qsort || '')) ss.value = st.qsort || '';  // set by a header click
  dir.disabled = !st.qsort; dir.textContent = st.qdesc ? '▾' : '▴';
  const pages = Math.ceil(d.shown / d.limit), page = Math.floor(d.offset / d.limit);
  put('#qpager', pages > 1 ? `<span class="pager"><button data-qpage="-1" ${page ? '' : 'disabled'}>‹</button>${d.offset + 1}–${Math.min(d.shown, d.offset + d.limit)} of ${d.shown}
    <button data-qpage="1" ${page < pages - 1 ? '' : 'disabled'}>›</button></span>` : '');
  put('#qstat', `<b style="color:var(--ink)">${d.total}</b> waiting${d.paused ? ' · <span class="warn" title="Paused in ComfyUI Queue Manager">⏸ paused</span>'
        : d.done_at ? ` · done ~${clock(d.done_at)} <span class="muted">(${dur(d.done_at - d.now)})</span>` : ''}
      ${d.unknown ? `<span class="muted" title="No finished job of these models yet">· ${d.unknown} not estimated</span>` : ''}
      ${d.unread ? `<span class="warn" title="${esc(d.unread_sample || '')}">⚠ ${d.unread} more ComfyUI reports, unreadable</span>` : ''}`);
  put('#qdupw', d.dups.length ? `<button id="qdups" class="danger" title="Same job as one ahead, or its image is already in the gallery">Remove ${d.dups.length} duplicate${d.dups.length > 1 ? 's' : ''}</button>` : '');
  put('#qsel', Q.sel.size ? `<div class="selbar"><b>${Q.sel.size} selected</b>
      <button data-qmove="top" title="Run first">Top</button><button data-qmove="up">Up</button><button data-qmove="down">Down</button><button data-qmove="bottom" title="Run last">Bottom</button>
      <button data-qact="name">Name prompts...</button><button data-qact="cancel" class="danger">Cancel</button><button data-qact="unsel">Clear selection</button></div>` : '');

  let rows = '', last = null;
  for (const j of d.pending) {  // grouped: the server sends the jobs group by group
    if (st.qgroup && j.group !== last) {
      const g = d.groups.find(x => x.key === j.group);
      rows += `<tr class="qgroup" data-group="${esc(j.group)}"><td colspan="10"><b>${esc(j.group)}</b> <small class="muted">${g.count} job${g.count > 1 ? 's' : ''}${g.seconds != null ? ` · ${dur(g.seconds)}` : ''}</small></td></tr>`;
      last = j.group;
    }
    rows += row(j);
  }
  put('#qrunw', d.running ? running(d.running) : '<p class="muted" style="margin:0 0 10px">Nothing running</p>');
  const th = (k, label) => `<th data-qsort="${k}" class="qsort${st.qsort === k ? ' on' : ''}" title="Sort the list (not the queue)">${label}${
    st.qsort === k ? (st.qdesc ? ' ▾' : ' ▴') : ''}</th>`;
  put('#qlistw', d.pending.length ? `<table class="list qlist${st.qsort ? ' sorted' : ''}"><tr><th></th><th class="qpos" title="Place in the queue">#</th>${th('prompt', 'Prompt')}${th('model', 'Model')}${th('loras', 'LoRAs')}${th('size', 'Size')}${
    th('settings', 'Settings')}${th('seed', 'Seed')}${th('takes', 'Takes')}<th data-qsort="" class="qsort${st.qsort ? '' : ' on'}" title="Queue order">Starts</th></tr>${rows}</table>
      ${d.shown < d.total ? `<p class="muted">${d.total - d.shown} hidden by the filter</p>` : ''}` : `<p class="muted">${d.total ? 'Nothing matches the filter' : 'Queue empty'}</p>`);
  put('#qdonew', d.finished.length ? `<h3 class="ptitle">Finished</h3><table class="list qlist done"><tr><th></th><th>Prompt</th><th>Model</th><th>LoRAs</th><th>Size</th><th>Settings</th><th>Seed</th><th>Took</th><th>At</th></tr>
      ${d.finished.slice(0, 40).map(fin).join('')}</table>` : '');
}

const cells = j => `<td class="t" title="${esc(j.positive)}">${j.prompt_alias ? aliasHtml(j.prompt_alias) : esc(j.positive || '') || '<span class="muted">?</span>'}</td><td class="m">${esc(j.model || '?')}</td>
  <td>${esc(lorasOf(j))}</td><td class="m">${esc(j.size || '')}</td><td>${esc(settingsOf(j))}</td><td class="m">${esc(j.seed ?? '')}</td>`;

function row(j) {
  const sel = Q.sel.has(j.id), open = Q.open.has(j.id);
  const tags = (j.dup_of ? '<span class="tag" title="Same job as one ahead">repeat</span>' : '') + (j.made ? '<span class="tag" title="Its image is in the gallery">made</span>' : '')
;
  return `<tr class="qjob${sel ? ' sel' : ''}" data-id="${esc(j.id)}" draggable="true">
      <td class="qh"><button class="icon qexp" aria-expanded="${open}" title="Details">${open ? '▾' : '▸'}</button></td><td class="m qpos">${j.pos}</td>
      ${cells(j).replace('</td>', `${tags}</td>`)}<td class="m">${dur(j.estimate)}</td><td class="m">${Q.data.paused ? '' : j.starts ? clock(j.starts) : '?'}</td></tr>
    ${open ? `<tr class="qdet"><td></td><td></td><td colspan="8">${details(j)}</td></tr>` : ''}`;
}

const details = j => `<div class="qd">
    <div>${esc(j.positive || '')}</div>
    <div class="muted">${[j.family_label, j.denoise != null && j.denoise !== 1 && `denoise ${j.denoise}`, j.guidance != null && `guidance ${j.guidance}`,
      j.shift != null && `shift ${j.shift}`, j.source, j.id].filter(Boolean).map(esc).join(' · ')}</div>
    <div><button data-qact="newtask" data-id="${esc(j.id)}">New task...</button> <button data-qact="nameone" data-id="${esc(j.id)}">${j.prompt_alias ? 'Rename' : 'Name'} prompt...</button></div></div>`;

function running(j) {
  const p = j.progress, pct = p ? Math.round(100 * p.value / p.max) : null;
  return `<div class="qrun" data-id="${esc(j.id)}" draggable="true"><div class="qrunhead"><b>Running</b>
      <span>${esc(promptOf(j))}</span><span class="muted">${[j.model, lorasOf(j), j.size, settingsOf(j), j.seed != null && `seed ${j.seed}`].filter(Boolean).map(esc).join(' · ')}</span>
      <span class="sp"></span><span class="m">${p ? `step ${p.value}/${p.max} · ` : ''}${dur(j.elapsed)}${j.left != null ? ` · ~${dur(j.left)} left` : ''}</span>
      <button data-qact="cancelrun" data-id="${esc(j.id)}" class="danger">Cancel</button></div>
    <div class="bar wide"><i style="width:${pct ?? (j.estimate && j.elapsed ? Math.min(99, Math.round(100 * j.elapsed / j.estimate)) : 0)}%"></i></div></div>`;
}

const fin = j => `<tr class="qfin" data-id="${esc(j.id)}" draggable="true"><td>${j.status === 'done' ? '<span class="ok">✓</span>' : '<span class="warn">✗</span>'}</td>
  ${cells(j)}<td class="m">${dur(j.seconds)}</td><td class="m">${j.finished ? clock(j.finished) : ''}</td></tr>
  ${j.error && j.error !== 'cancelled' ? `<tr class="qdet"><td></td><td colspan="8" class="warn">${esc(j.error)}</td></tr>` : ''}`;

// a job's name for ComfyUI's tab: the prompt's alias, else the id's start
function nameOf(id) {
  const d = Q.data, j = [d.running, ...d.pending, ...d.finished].find(x => x?.id === id);
  return j?.prompt_alias || id.slice(0, 8);
}

// name the prompts of jobs not run yet: their images arrive already named
function nameJobs(ids) {
  const d = Q.data, jobs = [d.running, ...d.pending, ...d.finished].filter(j => j && ids.includes(j.id) && j.prompt_hash);
  if (!jobs.length) return toast('No prompt to name');
  const hashes = [...new Set(jobs.map(j => j.prompt_hash))], aliases = [...new Set(jobs.map(j => j.prompt_alias || ''))];
  aliasDialog(hashes, aliases.length === 1 ? aliases[0] : '', `${ids.length} job${ids.length > 1 ? 's' : ''}, ${hashes.length} prompt${hashes.length > 1 ? 's' : ''}`, [],
    async alias => { const r = await jpost('/api/queue/name', { ids: jobs.map(j => j.id), alias }); drawQueue(); return r; });
}

// ---------------------------------------------------------------- actions
const order = () => Q.data.ids;  // every job shown (all pages), in the order listed
// the selection as seen (sorted or not): moved as one block in this order
const selected = () => order().filter(i => Q.sel.has(i));

async function act(fn, done) {
  Q.busy = true;
  try { const r = await fn(); if (done) toast(done(r)); }
  catch (e) { toast(errText(e)); }
  finally { Q.busy = false; drawQueue(); }
}

function move(ids, to, ref) {
  if (!ids.length) return;
  return act(() => jpost('/api/queue/move', { ids, to, ref }), r => r.skipped ? `${r.moved} moved, ${r.skipped} had started` : `${r.moved} moved`);
}

const step = dir => move(selected(), dir);  // one place, in the whole queue

function cancel(ids) {
  if (!ids.length || !confirm(`Cancel ${ids.length} job${ids.length > 1 ? 's' : ''}?`)) return;
  return act(() => jpost('/api/queue/cancel', { ids }), r => `${r.cancelled} cancelled`).then(() => ids.forEach(i => Q.sel.delete(i)));
}

function removeDups() {
  const ds = Q.data.dups, rep = Q.data.repeats, made = ds.length - rep;
  const why = [rep && `${rep} repeat a job ahead`, made && `${made} already in the gallery`].filter(Boolean).join(', ');
  if (!confirm(`Remove ${ds.length} duplicate job${ds.length > 1 ? 's' : ''}? (${why})`)) return;
  act(() => jpost('/api/queue/cancel', { ids: ds }), r => `${r.cancelled} removed`);
}

function pick(id, e) {
  const all = order();
  Q.focus = id;
  if (e.shiftKey && Q.anchor && all.includes(Q.anchor)) {
    const a = all.indexOf(Q.anchor), b = all.indexOf(id);
    if (!(e.ctrlKey || e.metaKey)) Q.sel.clear();
    all.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(i => Q.sel.add(i));
  } else if (e.ctrlKey || e.metaKey) { Q.sel.has(id) ? Q.sel.delete(id) : Q.sel.add(id); Q.anchor = id; }
  else { Q.sel = new Set([id]); Q.anchor = id; }
  render();
}

const gal = $('#gal'), tools = $('#vtools');
gal.addEventListener('click', e => {
  if (st.tab !== 'queue') return;
  const sh = e.target.closest('th.qsort');
  if (sh) {  // asc, desc, back to queue order
    const k = sh.dataset.qsort;
    if (!k || st.qsort !== k) { st.qsort = k; st.qdesc = false; } else if (!st.qdesc) st.qdesc = true; else { st.qsort = ''; st.qdesc = false; }
    save(); Q.offset = 0; return drawQueue();
  }
  const b = e.target.closest('[data-qact]');
  if (b?.dataset.qact === 'newtask') return openGen({ task: b.dataset.id });
  if (b?.dataset.qact === 'nameone') return nameJobs([b.dataset.id]);
  if (b?.dataset.qact === 'cancelrun') return cancel([b.dataset.id]);
  const exp = e.target.closest('.qexp'), tr = e.target.closest('tr.qjob');
  if (exp && tr) { Q.open.has(tr.dataset.id) ? Q.open.delete(tr.dataset.id) : Q.open.add(tr.dataset.id); return render(); }
  const g = e.target.closest('tr.qgroup');
  if (g) {  // a group header selects its jobs, on every page (Ctrl: adds them)
    const ids = Q.data.groups.find(x => x.key === g.dataset.group)?.ids || [];
    if (!(e.ctrlKey || e.metaKey)) Q.sel.clear();
    ids.forEach(i => Q.sel.add(i));
    return render();
  }
  if (tr) pick(tr.dataset.id, e);
});
gal.addEventListener('dblclick', e => { const tr = e.target.closest('tr.qjob, tr.qfin'); if (st.tab === 'queue' && tr) openGen({ task: tr.dataset.id }); });
gal.addEventListener('contextmenu', e => {
  const tr = e.target.closest('tr.qjob'); if (st.tab !== 'queue' || !tr) return;
  e.preventDefault();
  if (!Q.sel.has(tr.dataset.id)) { Q.sel = new Set([tr.dataset.id]); Q.anchor = Q.focus = tr.dataset.id; render(); }
  const j = Q.data.pending.find(x => x.id === tr.dataset.id), n = Q.sel.size;
  showCtx(e.clientX, e.clientY, [
    { label: 'Move to top', run: () => move(selected(), 'top') }, { label: 'Move to bottom', run: () => move(selected(), 'bottom') }, '-',
    { label: 'New task...', run: () => openGen({ task: j.id }) },
    { label: n > 1 ? 'Name prompts...' : j.prompt_alias ? 'Rename prompt...' : 'Name prompt...', run: () => nameJobs(selected()) },
    { label: `Cancel ${n > 1 ? `${n} jobs` : 'this job'}`, danger: true, run: () => cancel(selected()) }]);
});

// dragging rows: the selection if the row is in it, else that row; dropped before or after another
gal.addEventListener('dragstart', e => {
  const done = e.target.closest?.('tr.qfin, .qrun');  // finished or running: only out, onto ComfyUI
  if (done) { forComfy(e, jobWorkflowUrl(done.dataset.id, nameOf(done.dataset.id))); e.dataTransfer.effectAllowed = 'copy'; return; }
  const tr = e.target.closest?.('tr.qjob'); if (!tr) return;
  if (!Q.sel.has(tr.dataset.id)) { Q.sel = new Set([tr.dataset.id]); Q.anchor = Q.focus = tr.dataset.id; $$('tr.qjob').forEach(r => r.classList.toggle('sel', r === tr)); }
  Q.dragging = true;
  e.dataTransfer.effectAllowed = 'copyMove';  // moved here, or its workflow opened in ComfyUI
  e.dataTransfer.setData('text/plain', tr.dataset.id);
  forComfy(e, jobWorkflowUrl(tr.dataset.id, nameOf(tr.dataset.id)));
  // a small label beside the cursor instead of the row's picture: the rows and the drop line stay visible
  const n = Q.sel.size, ghost = document.createElement('div');
  ghost.className = 'qghost'; ghost.textContent = `${n} job${n > 1 ? 's' : ''}`;
  document.body.appendChild(ghost);
  e.dataTransfer.setDragImage(ghost, -14, -10);
  setTimeout(() => ghost.remove());
  $$('tr.qjob').forEach(r => r.classList.toggle('moving', Q.sel.has(r.dataset.id)));
});
const dropAt = e => {
  const tr = e.target.closest?.('tr.qjob');
  if (!tr || Q.sel.has(tr.dataset.id)) return null;
  const r = tr.getBoundingClientRect();
  return { tr, to: e.clientY < r.top + r.height / 2 ? 'before' : 'after' };
};
const clearDrop = () => $$('tr.drop-before, tr.drop-after').forEach(r => r.classList.remove('drop-before', 'drop-after'));
gal.addEventListener('dragover', e => {
  if (!Q.dragging) return;
  const at = dropAt(e); clearDrop();
  if (!at) return;
  e.preventDefault();
  at.tr.classList.add('drop-' + at.to);
});
gal.addEventListener('drop', e => {
  const at = Q.dragging && dropAt(e); clearDrop();
  if (!at) return;
  e.preventDefault();
  Q.dragging = false;
  move(selected(), at.to, at.tr.dataset.id);
});
gal.addEventListener('dragend', () => { Q.dragging = false; clearDrop(); $$('tr.moving').forEach(r => r.classList.remove('moving')); });

tools.addEventListener('click', e => {
  if (st.tab !== 'queue') return;
  const m = e.target.closest('[data-qmove]')?.dataset.qmove;
  if (m) return move(selected(), m);
  const pg = e.target.closest('[data-qpage]')?.dataset.qpage;
  if (pg) { Q.offset = Math.max(0, Q.offset + +pg * PAGE); $('#view').scrollTop = 0; return drawQueue(); }
  const a = e.target.closest('[data-qact]')?.dataset.qact;
  if (a === 'cancel') return cancel(selected());
  if (a === 'name') return nameJobs(selected());
  if (a === 'unsel') { Q.sel.clear(); return render(); }
  if (e.target.id === 'qdups') return removeDups();
  if (e.target.id === 'qdir' && st.qsort) { st.qdesc = !st.qdesc; save(); Q.offset = 0; return drawQueue(); }
});
tools.addEventListener('input', e => {
  if (st.tab !== 'queue' || e.target.id !== 'qfilter') return;
  st.qq = e.target.value; save(); Q.offset = 0;
  clearTimeout(filterT); filterT = setTimeout(drawQueue, 250);
});
tools.addEventListener('change', e => {
  if (st.tab !== 'queue') return;
  if (e.target.id === 'qgroup') st.qgroup = e.target.value;
  else if (e.target.id === 'qsortsel') { st.qsort = e.target.value; st.qdesc = false; }
  else return;
  save(); Q.offset = 0; drawQueue();
});

document.addEventListener('keydown', e => {
  if (st.tab !== 'queue' || !Q.data || e.target.matches('input,textarea,select') || document.querySelector('.overlay.open, #gen.open')) return;
  if (e.key === 'Delete' && Q.sel.size) { e.preventDefault(); cancel(selected()); }
  if (e.key === 'Escape' && Q.sel.size) { Q.sel.clear(); render(); }
  if ((e.ctrlKey || e.metaKey) && e.key === 'a') { e.preventDefault(); Q.sel = new Set(Q.data.ids); render(); }  // every page
  if (e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown') && Q.sel.size) { e.preventDefault(); step(e.key === 'ArrowUp' ? 'up' : 'down'); }
  else if (!e.altKey && !e.ctrlKey && !e.metaKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown') && Q.sel.size) { e.preventDefault(); walk(e.key === 'ArrowUp' ? -1 : 1, e.shiftKey); }
});

// arrows: the next job; Shift+arrows: grow or shrink the selection from where it started, like Shift+click
async function walk(by, extend) {
  const all = order(), from = all.indexOf(Q.focus) < 0 ? all.indexOf(selected()[by < 0 ? 0 : Q.sel.size - 1]) : all.indexOf(Q.focus);
  const i = Math.min(all.length - 1, Math.max(0, from + by)), id = all[i];
  if (id === undefined || (i === from && Q.sel.size === 1)) return;
  Q.focus = id;
  if (extend && Q.anchor && all.includes(Q.anchor)) {
    const a = all.indexOf(Q.anchor);
    Q.sel = new Set(all.slice(Math.min(a, i), Math.max(a, i) + 1));
  } else { Q.sel = new Set([id]); Q.anchor = id; }
  const page = Math.floor(i / PAGE) * PAGE;  // the job is on another page: go there
  if (page !== Q.offset) { Q.offset = page; await drawQueue(); } else render();
  $(`tr.qjob[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: 'nearest' });
}
