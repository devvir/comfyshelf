// The Queue tab: ComfyUI's queue, whoever queued the jobs. Select like files, move (buttons, menu, drag),
// cancel, filter, group, remove duplicates; when each job should start; the finished ones below.
import { $, $$, esc, api, jpost, toast, errText } from './util.js';
import { st, save } from './state.js';
import { showCtx } from './menu.js';
import { openGen } from './gen.js';

const Q = { data: null, sel: new Set(), anchor: null, open: new Set(), dragging: false, busy: false };
let pollT;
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
const groupKey = j => ({ prompt: promptOf(j) || '(no prompt)', model: j.model || '?', family: j.family_label || '?', loras: lorasOf(j) || 'no LoRAs', source: j.source })[st.qgroup] ?? '';
const matches = (j, q) => !q || [promptOf(j), j.positive, j.model, lorasOf(j), j.family_label, j.source, String(j.seed ?? '')].join(' ').toLowerCase().includes(q);

// ---------------------------------------------------------------- drawing
export async function drawQueue() {
  clearTimeout(pollT);
  if (st.tab !== 'queue') return;
  if (!Q.dragging && !Q.busy) {
    try { Q.data = await api('/api/queue'); } catch (e) { $('#vtools').innerHTML = `<div class="tools warnbox">${esc(errText(e))}</div>`; }
    if (st.tab !== 'queue') return;
    if (Q.data) render();
  }
  pollT = setTimeout(drawQueue, Q.data && (Q.data.running || Q.data.pending.length) ? 2000 : 6000);
}

function render() {
  const d = Q.data, ids = new Set(d.pending.map(j => j.id));
  Q.sel = new Set([...Q.sel].filter(i => ids.has(i)));  // gone (ran, cancelled): no longer selected
  const q = ($('#qfilter')?.value ?? st.qq ?? '').trim().toLowerCase();
  const dups = d.pending.filter(j => j.dup_of || j.made);
  const focused = document.activeElement?.id;
  $('#vtools').innerHTML = `<div class="tools">
      <b style="color:var(--ink)">${d.pending.length}</b> waiting${d.done_at ? ` · done ~${clock(d.done_at)} <span class="muted">(${dur(d.done_at - d.now)})</span>` : ''}
      ${d.unknown ? `<span class="muted" title="No finished job of these models yet">· ${d.unknown} not estimated</span>` : ''}
      ${d.unread ? `<span class="warn" title="${esc(d.unread_sample || '')}">⚠ ${d.unread} more ComfyUI reports, unreadable</span>` : ''}
      ${dups.length ? `<button id="qdups" class="danger" title="Same job as one ahead, or its image is already in the gallery">Remove ${dups.length} duplicate${dups.length > 1 ? 's' : ''}</button>` : ''}
      <span class="sp"></span>
      <input id="qfilter" type="search" placeholder="Filter" value="${esc(st.qq || '')}" style="width:200px">
      <label>Group by <select id="qgroup">${GROUPS.map(([v, l]) => `<option value="${v}" ${v === st.qgroup ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
    </div>${Q.sel.size ? `<div class="selbar"><b>${Q.sel.size} selected</b>
      <button data-qmove="top" title="Run first">Top</button><button data-qmove="up">Up</button><button data-qmove="down">Down</button><button data-qmove="bottom" title="Run last">Bottom</button>
      <button data-qact="cancel" class="danger">Cancel</button><button data-qact="unsel">Clear selection</button></div>` : ''}`;
  if (focused === 'qfilter') { const f = $('#qfilter'); f.focus(); f.setSelectionRange(f.value.length, f.value.length); }

  const shown = d.pending.filter(j => matches(j, q));
  let rows = '';
  if (st.qgroup) {
    const groups = new Map();
    for (const j of shown) (groups.get(groupKey(j)) || groups.set(groupKey(j), []).get(groupKey(j))).push(j);
    for (const [k, js] of groups) {
      const secs = js.every(j => j.estimate != null) ? js.reduce((n, j) => n + j.estimate, 0) : null;
      rows += `<tr class="qgroup" data-group="${esc(k)}"><td colspan="9"><b>${esc(k)}</b> <small class="muted">${js.length} job${js.length > 1 ? 's' : ''}${secs != null ? ` · ${dur(secs)}` : ''}</small></td></tr>`;
      rows += js.map(row).join('');
    }
  } else rows = shown.map(row).join('');

  $('#gal').innerHTML = `${d.running ? running(d.running) : '<p class="muted" style="margin:0 0 10px">Nothing running</p>'}
    ${d.pending.length ? `<table class="list qlist"><tr><th></th><th>Prompt</th><th>Model</th><th>LoRAs</th><th>Size</th><th>Settings</th><th>Seed</th><th>Takes</th><th>Starts</th></tr>${rows}</table>
      ${shown.length < d.pending.length ? `<p class="muted">${d.pending.length - shown.length} hidden by the filter</p>` : ''}` : '<p class="muted">Queue empty</p>'}
    ${d.finished.length ? `<h3 class="ptitle">Finished</h3><table class="list qlist done"><tr><th></th><th>Prompt</th><th>Model</th><th>LoRAs</th><th>Size</th><th>Settings</th><th>Seed</th><th>Took</th><th>At</th></tr>
      ${d.finished.slice(0, 40).map(fin).join('')}</table>` : ''}`;
}

const cells = j => `<td class="t" title="${esc(j.positive)}">${esc(promptOf(j)) || '<span class="muted">?</span>'}</td><td class="m">${esc(j.model || '?')}</td>
  <td>${esc(lorasOf(j))}</td><td class="m">${esc(j.size || '')}</td><td>${esc(settingsOf(j))}</td><td class="m">${esc(j.seed ?? '')}</td>`;

function row(j) {
  const sel = Q.sel.has(j.id), open = Q.open.has(j.id);
  const tags = (j.dup_of ? '<span class="tag" title="Same job as one ahead">repeat</span>' : '') + (j.made ? '<span class="tag" title="Its image is in the gallery">made</span>' : '')
;
  return `<tr class="qjob${sel ? ' sel' : ''}" data-id="${esc(j.id)}" draggable="true">
      <td class="qh"><button class="icon qexp" aria-expanded="${open}" title="Details">${open ? '▾' : '▸'}</button></td>
      ${cells(j).replace('</td>', `${tags}</td>`)}<td class="m">${dur(j.estimate)}</td><td class="m">${j.starts ? clock(j.starts) : '?'}</td></tr>
    ${open ? `<tr class="qdet"><td></td><td colspan="8">${details(j)}</td></tr>` : ''}`;
}

const details = j => `<div class="qd">
    <div>${esc(j.positive || '')}</div>
    <div class="muted">${[j.family_label, j.denoise != null && j.denoise !== 1 && `denoise ${j.denoise}`, j.guidance != null && `guidance ${j.guidance}`,
      j.shift != null && `shift ${j.shift}`, j.source, j.id].filter(Boolean).map(esc).join(' · ')}</div>
    <div><button data-qact="newtask" data-id="${esc(j.id)}">New task...</button></div></div>`;

function running(j) {
  const p = j.progress, pct = p ? Math.round(100 * p.value / p.max) : null;
  return `<div class="qrun" data-id="${esc(j.id)}"><div class="qrunhead"><b>Running</b>
      <span>${esc(promptOf(j))}</span><span class="muted">${esc(j.model || '')} · ${esc(j.size || '')} · ${esc(settingsOf(j))}</span>
      <span class="sp"></span><span class="m">${p ? `step ${p.value}/${p.max} · ` : ''}${dur(j.elapsed)}${j.left != null ? ` · ~${dur(j.left)} left` : ''}</span>
      <button data-qact="cancelrun" data-id="${esc(j.id)}" class="danger">Cancel</button></div>
    <div class="bar wide"><i style="width:${pct ?? (j.estimate && j.elapsed ? Math.min(99, Math.round(100 * j.elapsed / j.estimate)) : 0)}%"></i></div></div>`;
}

const fin = j => `<tr class="qfin" data-id="${esc(j.id)}"><td>${j.status === 'done' ? '<span class="ok">✓</span>' : '<span class="warn">✗</span>'}</td>
  ${cells(j)}<td class="m">${dur(j.seconds)}</td><td class="m">${j.finished ? clock(j.finished) : ''}</td></tr>
  ${j.error && j.error !== 'cancelled' ? `<tr class="qdet"><td></td><td colspan="8" class="warn">${esc(j.error)}</td></tr>` : ''}`;

// ---------------------------------------------------------------- actions
const order = () => Q.data.pending.map(j => j.id);
const selected = () => order().filter(i => Q.sel.has(i));  // in queue order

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

// one place up or down: before the job above the first selected one, after the one below the last
function step(dir) {
  const ids = selected(), all = order(), rest = all.filter(i => !Q.sel.has(i));
  if (!ids.length) return;
  if (dir === 'up') {
    const above = all.slice(0, all.indexOf(ids[0])).filter(i => !Q.sel.has(i)).pop();
    return above ? move(ids, 'before', above) : null;
  }
  const below = all.slice(all.indexOf(ids[ids.length - 1]) + 1).find(i => !Q.sel.has(i));
  return below && rest.length ? move(ids, 'after', below) : null;
}

function cancel(ids) {
  if (!ids.length || !confirm(`Cancel ${ids.length} job${ids.length > 1 ? 's' : ''}?`)) return;
  return act(() => jpost('/api/queue/cancel', { ids }), r => `${r.cancelled} cancelled`).then(() => ids.forEach(i => Q.sel.delete(i)));
}

function removeDups() {
  const ds = Q.data.pending.filter(j => j.dup_of || j.made);
  const rep = ds.filter(j => j.dup_of).length, made = ds.length - rep;
  const why = [rep && `${rep} repeat a job ahead`, made && `${made} already in the gallery`].filter(Boolean).join(', ');
  if (!confirm(`Remove ${ds.length} duplicate job${ds.length > 1 ? 's' : ''}? (${why})`)) return;
  act(() => jpost('/api/queue/cancel', { ids: ds.map(j => j.id) }), r => `${r.cancelled} removed`);
}

function pick(id, e) {
  const all = order();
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
  const b = e.target.closest('[data-qact]');
  if (b?.dataset.qact === 'newtask') return openGen({ task: b.dataset.id });
  if (b?.dataset.qact === 'cancelrun') return cancel([b.dataset.id]);
  const exp = e.target.closest('.qexp'), tr = e.target.closest('tr.qjob');
  if (exp && tr) { Q.open.has(tr.dataset.id) ? Q.open.delete(tr.dataset.id) : Q.open.add(tr.dataset.id); return render(); }
  const g = e.target.closest('tr.qgroup');
  if (g) {  // a group header selects its jobs (Ctrl: adds them)
    const ids = Q.data.pending.filter(j => groupKey(j) === g.dataset.group).map(j => j.id);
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
  if (!Q.sel.has(tr.dataset.id)) { Q.sel = new Set([tr.dataset.id]); Q.anchor = tr.dataset.id; render(); }
  const j = Q.data.pending.find(x => x.id === tr.dataset.id), n = Q.sel.size;
  const same = (label, k) => ({ label, run: () => { Q.sel = new Set(Q.data.pending.filter(x => k(x) === k(j)).map(x => x.id)); render(); } });
  showCtx(e.clientX, e.clientY, [
    { label: 'Move to top', run: () => move(selected(), 'top') }, { label: 'Move to bottom', run: () => move(selected(), 'bottom') }, '-',
    same('Select same prompt', promptOf), same('Select same model', x => x.model), '-',
    { label: 'New task...', run: () => openGen({ task: j.id }) },
    { label: `Cancel ${n > 1 ? `${n} jobs` : 'this job'}`, danger: true, run: () => cancel(selected()) }]);
});

// dragging rows: the selection if the row is in it, else that row; dropped before or after another
gal.addEventListener('dragstart', e => {
  const tr = e.target.closest?.('tr.qjob'); if (!tr) return;
  if (!Q.sel.has(tr.dataset.id)) { Q.sel = new Set([tr.dataset.id]); Q.anchor = tr.dataset.id; $$('tr.qjob').forEach(r => r.classList.toggle('sel', r === tr)); }
  Q.dragging = true;
  e.dataTransfer.effectAllowed = 'move';
  e.dataTransfer.setData('text/plain', tr.dataset.id);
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
gal.addEventListener('dragend', () => { Q.dragging = false; clearDrop(); });

tools.addEventListener('click', e => {
  if (st.tab !== 'queue') return;
  const m = e.target.closest('[data-qmove]')?.dataset.qmove;
  if (m === 'top' || m === 'bottom') return move(selected(), m);
  if (m) return step(m);
  const a = e.target.closest('[data-qact]')?.dataset.qact;
  if (a === 'cancel') return cancel(selected());
  if (a === 'unsel') { Q.sel.clear(); return render(); }
  if (e.target.id === 'qdups') return removeDups();
});
tools.addEventListener('input', e => { if (st.tab === 'queue' && e.target.id === 'qfilter') { st.qq = e.target.value; save(); render(); } });
tools.addEventListener('change', e => { if (st.tab === 'queue' && e.target.id === 'qgroup') { st.qgroup = e.target.value; save(); render(); } });

document.addEventListener('keydown', e => {
  if (st.tab !== 'queue' || !Q.data || e.target.matches('input,textarea,select') || document.querySelector('.overlay.open, #gen.open')) return;
  if (e.key === 'Delete' && Q.sel.size) { e.preventDefault(); cancel(selected()); }
  if (e.key === 'Escape' && Q.sel.size) { Q.sel.clear(); render(); }
  if ((e.ctrlKey || e.metaKey) && e.key === 'a') {
    e.preventDefault();
    const q = (st.qq || '').trim().toLowerCase();
    Q.sel = new Set(Q.data.pending.filter(j => matches(j, q)).map(j => j.id)); render();
  }
  if (e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown') && Q.sel.size) { e.preventDefault(); step(e.key === 'ArrowUp' ? 'up' : 'down'); }
});
