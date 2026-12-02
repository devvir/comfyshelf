// The Prompts tab: alias groups (each one folder) you can open to see and move their prompts, inside their
// category when they have one ("category/name"), then the unnamed ones.
import { $, $$, esc, api, jput, noteInput, saveNote } from './util.js';
import { st } from './state.js';
import { loadFacets } from './filters.js';
import { saveCategory } from './aliases.js';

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
  $('#vtools').innerHTML = `<div class="tools"><b style="color:var(--ink)">${groups.size}</b> aliases, ${ps.length - un.length} prompts in them${un.length ? `, <span style="color:var(--acc)">${un.length} unnamed</span>` : ''}
    <span class="sp"></span><span id="nsel">0 selected</span><input id="balias" list="aliaslist" placeholder="alias"><button id="bapply" disabled>Set alias</button><button id="bclear" disabled>Remove alias</button></div>`;
  const imgs = ms => ms.reduce((n, p) => n + p.count, 0);
  const group = (alias, members, name = alias) => `<details class="pgroup" data-alias="${esc(alias)}" ${open.has(alias) ? 'open' : ''}>
      <summary><b>${esc(name)}</b> <small>${members.length} prompt${members.length > 1 ? 's' : ''} · ${imgs(members)} images</small></summary>
      <div class="row" style="margin:6px 0"><label>Alias <input class="galias" data-hashes="${esc(members.map(p => p.hash).join(' '))}" list="aliaslist" value="${esc(alias)}"></label></div>
      ${table(members)}</details>`;
  // categories and aliases without one, A-Z together
  // every alias is in a category ("outdoors/park" and "outdoors", its main name, in outdoors): one with
  // more than its main name is a section of its own
  const cats = new Map(), top = [];
  for (const [alias, members] of groups) {
    const c = alias.split('/')[0];
    if (!cats.has(c)) cats.set(c, []);
    cats.get(c).push([alias, members]);
  }
  for (const [c, gs] of cats) {
    if (gs.length === 1 && gs[0][0] === c) top.push({ name: c, html: group(c, gs[0][1]) });
    else { gs.sort(([a], [b]) => (a !== c) - (b !== c) || a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' })); top.push({ name: c, cat: c }); }
  }
  const catHtml = c => { const gs = cats.get(c), all = gs.flatMap(([, ms]) => ms);
    return `<details class="pgroup pcatg" data-cat="${esc(c)}" ${open.has('cat:' + c) ? 'open' : ''}>
      <summary><b>${esc(c)}</b> <small>${gs.length} names · ${all.length} prompt${all.length > 1 ? 's' : ''} · ${imgs(all)} images</small></summary>
      <div class="row" style="margin:6px 0"><label>Category <input class="gcat" data-old="${esc(c)}" value="${esc(c)}" title="Renames every name in it"></label></div>
      ${gs.map(([alias, members]) => group(alias, members, alias === c ? '(main)' : alias.slice(c.length + 1))).join('')}</details>`; };
  top.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }));
  $('#gal').innerHTML = `<p class="hint" style="margin:0 0 10px">Alias = folder: "category/name" is a folder inside the category's. Run <b>Move</b> after changes.</p>
    ${top.map(t => t.cat ? catHtml(t.cat) : t.html).join('')}
    ${un.length ? `<h3 class="ptitle">Unnamed</h3>${table(un)}` : ''}`;
  const upd = () => { const n = $$('.psel:checked').length; $('#nsel').textContent = n + ' selected'; $('#bapply').disabled = $('#bclear').disabled = !n; };
  $$('#gal .psel').forEach(cb => cb.addEventListener('change', upd));
  const bulk = async alias => { await jput('/api/prompts', { hashes: $$('.psel:checked').map(cb => cb.value), alias }); await loadFacets(); drawPrompts(); };
  $('#bapply').onclick = () => bulk($('#balias').value);
  $('#bclear').onclick = () => bulk('');
}

$('#gal').addEventListener('toggle', e => {
  const d = e.target.closest?.('.pgroup'); if (!d) return;
  const k = d.dataset.cat != null ? 'cat:' + d.dataset.cat : d.dataset.alias;
  d.open ? open.add(k) : open.delete(k);
}, true);
$('#gal').addEventListener('change', async e => {
  if (st.tab !== 'prompts') return;
  const t = e.target;
  if (t.dataset.noteKind) return saveNote(t);
  if (t.classList.contains('gcat')) {  // rename a category: every alias in it
    const r = await saveCategory(t.dataset.old, t.value.trim());
    if (open.delete('cat:' + t.dataset.old) && r.category) open.add('cat:' + r.category);
    return drawPrompts();
  }
  if (t.classList.contains('galias')) {  // rename a group: all its prompts
    const alias = t.value.trim();
    open.delete(t.closest('.pgroup').dataset.alias); if (alias) open.add(alias);
    await jput('/api/prompts', { hashes: t.dataset.hashes.split(' '), alias }); await loadFacets(); return drawPrompts();
  }
  if (t.dataset.h) { await jput('/api/prompts/' + encodeURIComponent(t.dataset.h), { alias: t.value }); await loadFacets(); drawPrompts(); }
});
