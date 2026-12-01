// The Prompts tab: alias groups (each one folder) you can open to see and move their prompts, then the unnamed ones.
import { $, $$, esc, api, jput, noteInput, saveNote } from './util.js';
import { st } from './state.js';
import { loadFacets } from './filters.js';

const open = new Set();  // groups left open across redraws

const row = p => `<tr><td><input type="checkbox" class="psel" value="${esc(p.hash)}" style="min-height:0"></td><td class="m">#${esc(p.short)}</td>
  <td class="m">${p.count}</td><td class="t">${esc(p.text)}${p.negative ? `<div class="neg">− ${esc(p.negative)}</div>` : ''}</td>
  <td><input data-h="${esc(p.hash)}" list="aliaslist" value="${esc(p.alias || '')}" placeholder="unnamed" title="Alias: move it to a group"></td>
  <td>${noteInput('prompt', p.hash, p.note)}</td></tr>`;
const table = ps => `<table class="list"><tr><th></th><th>Hash</th><th>Images</th><th>Prompt</th><th>Alias</th><th>Note</th></tr>${ps.map(row).join('')}</table>`;

export async function drawPrompts() {
  const ps = await api('/api/prompts');
  if (st.tab !== 'prompts') return;
  const groups = new Map();
  for (const p of ps.filter(p => p.alias)) (groups.get(p.alias) || groups.set(p.alias, []).get(p.alias)).push(p);
  const un = ps.filter(p => !p.alias);
  $('#vtools').innerHTML = `<div class="tools"><b style="color:var(--ink)">${groups.size}</b> groups, ${ps.length - un.length} prompts in them${un.length ? `, <span style="color:var(--acc)">${un.length} unnamed</span>` : ''}
    <span class="sp"></span><span id="nsel">0 selected</span><input id="balias" list="aliaslist" placeholder="alias"><button id="bapply" disabled>Set alias</button><button id="bclear" disabled>Remove alias</button></div>`;
  $('#gal').innerHTML = `<p class="hint" style="margin:0 0 10px">Alias = folder name. Run <b>Move</b> after changes.</p>
    ${[...groups].map(([alias, members]) => `<details class="pgroup" data-alias="${esc(alias)}" ${open.has(alias) ? 'open' : ''}>
      <summary><b>${esc(alias)}</b> <small>${members.length} prompt${members.length > 1 ? 's' : ''} · ${members.reduce((n, p) => n + p.count, 0)} images</small></summary>
      <div class="row" style="margin:6px 0"><label>Alias <input class="galias" data-hashes="${esc(members.map(p => p.hash).join(' '))}" list="aliaslist" value="${esc(alias)}"></label></div>
      ${table(members)}</details>`).join('')}
    ${un.length ? `<h3 class="ptitle">Unnamed</h3>${table(un)}` : ''}`;
  const upd = () => { const n = $$('.psel:checked').length; $('#nsel').textContent = n + ' selected'; $('#bapply').disabled = $('#bclear').disabled = !n; };
  $$('#gal .psel').forEach(cb => cb.addEventListener('change', upd));
  const bulk = async alias => { await jput('/api/prompts', { hashes: $$('.psel:checked').map(cb => cb.value), alias }); await loadFacets(); drawPrompts(); };
  $('#bapply').onclick = () => bulk($('#balias').value);
  $('#bclear').onclick = () => bulk('');
}

$('#gal').addEventListener('toggle', e => {
  const d = e.target.closest?.('.pgroup'); if (!d) return;
  d.open ? open.add(d.dataset.alias) : open.delete(d.dataset.alias);
}, true);
$('#gal').addEventListener('change', async e => {
  if (st.tab !== 'prompts') return;
  const t = e.target;
  if (t.dataset.noteKind) return saveNote(t);
  if (t.classList.contains('galias')) {  // rename a group: all its prompts
    const alias = t.value.trim();
    open.delete(t.closest('.pgroup').dataset.alias); if (alias) open.add(alias);
    await jput('/api/prompts', { hashes: t.dataset.hashes.split(' '), alias }); await loadFacets(); return drawPrompts();
  }
  if (t.dataset.h) { await jput('/api/prompts/' + encodeURIComponent(t.dataset.h), { alias: t.value }); await loadFacets(); drawPrompts(); }
});
