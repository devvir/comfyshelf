// The tabs: gallery, and the two name tables (prompt aliases; model and LoRA short names).
import { $, $$, esc, api, jput } from './util.js';
import { st, save } from './state.js';
import { loadFacets, drawFilters } from './filters.js';
import { loadImages } from './gallery/view.js';

async function drawPrompts() {
  const ps = await api('/api/prompts');
  const un = ps.filter(p => !p.alias).length;
  $('#vtools').innerHTML = `<div class="tools"><b style="color:var(--ink)">${ps.length}</b> prompts${un ? `, <span style="color:var(--acc)">${un} unnamed</span> first` : ''}
    <span class="sp"></span><span id="nsel">0 selected</span><input id="balias" list="aliaslist" placeholder="alias"><button id="bapply" disabled>Set alias</button><button id="bclear" disabled>Remove alias</button></div>`;
  $('#gal').innerHTML = `<p style="color:var(--muted);margin-top:0">Alias = folder name; several prompts can share one. Run <b>Move</b> after changes.</p>
    <table class="list"><tr><th><input type="checkbox" id="pall" aria-label="Select all" style="min-height:0"></th><th>Hash</th><th>Alias (folder)</th><th>Images</th><th>Positive</th><th>Negative</th></tr>${ps.map(p => `<tr class="${p.alias ? '' : 'unnamed'}"><td><input type="checkbox" class="psel" value="${esc(p.hash)}" style="min-height:0"></td><td class="m">#${esc(p.short)}</td>
    <td><input data-h="${esc(p.hash)}" list="aliaslist" value="${esc(p.alias || '')}" placeholder="unnamed"></td><td class="m">${p.count}</td><td class="t">${esc(p.text)}</td><td class="t" style="color:var(--muted)">${esc(p.negative || '')}</td></tr>`).join('')}</table>`;
  const upd = () => { const n = $$('.psel:checked').length; $('#nsel').textContent = n + ' selected'; $('#bapply').disabled = $('#bclear').disabled = !n; };
  $$('#gal .psel').forEach(cb => cb.addEventListener('change', upd));
  $('#pall').addEventListener('change', e => { $$('.psel').forEach(cb => cb.checked = e.target.checked); upd(); });
  const bulk = async alias => { await jput('/api/prompts', { hashes: $$('.psel:checked').map(cb => cb.value), alias }); await loadFacets(); drawPrompts(); };
  $('#bapply').onclick = () => bulk($('#balias').value);
  $('#bclear').onclick = () => bulk('');
}

async function drawNames() {
  const as = await api('/api/aliases');
  $('#vtools').innerHTML = `<div class="tools">Short names in folder names (<code>model|lora|lora</code>). Empty: file name. Run <b>Move</b> after changes.</div>`;
  $('#gal').innerHTML = `<table class="list"><tr><th>Kind</th><th>File name</th><th>Short name</th></tr>${as.map(a => `<tr><td class="m">${esc(a.kind)}</td><td class="m">${esc(a.name)}</td>
    <td><input data-kind="${esc(a.kind)}" data-name="${esc(a.name)}" value="${esc(a.alias)}" placeholder="${esc(a.name)}"></td></tr>`).join('')}</table>`;
}

$('#gal').addEventListener('change', async e => {
  const t = e.target;
  if (t.dataset.h && st.tab === 'prompts') { await jput('/api/prompts/' + encodeURIComponent(t.dataset.h), { alias: t.value }); t.style.borderColor = 'var(--acc)'; loadFacets(); }
  if (t.dataset.kind) { await jput('/api/aliases', { kind: t.dataset.kind, name: t.dataset.name, alias: t.value }); t.style.borderColor = 'var(--acc)'; loadFacets(); }
});

export function showTab(t) {
  st.tab = t; save();
  $$('.tabs button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === t)));
  $('#main').classList.toggle('full', t !== 'gallery');
  $('#gal').innerHTML = '';
  if (t === 'gallery') { drawFilters(); loadImages(); } else if (t === 'prompts') drawPrompts(); else drawNames();
}
document.querySelector('.tabs').addEventListener('click', e => { const b = e.target.closest('button'); if (b) showTab(b.dataset.tab); });
