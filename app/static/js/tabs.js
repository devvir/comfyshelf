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

// ComfyShelf's workflow per model family, and what needs fixing
export async function drawWorkflows() {
  $('#vtools').innerHTML = '<div class="tools">Loading…</div>';
  let o; try { o = await api('/api/workflows'); } catch (e) { $('#vtools').innerHTML = `<div class="tools warnbox">${esc(e.message)}</div>`; return; }
  markWorkflows(o);
  if (st.tab !== 'workflows') return;
  const ok = '<span class="ok">✓</span>', warn = '<span class="warn">⚠</span>';
  const pick = (have, attrs) => `<select ${attrs}><option value="">or use one of yours…</option>${have.map(h => `<option value="${esc(h)}">${esc(h)}</option>`).join('')}</select>`;
  const dl = (url, folder) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">download</a>${folder ? ` to models/${esc(folder)}` : ''}` : '';
  const used = o.families.filter(f => f.models), unused = o.families.filter(f => !f.models);
  $('#vtools').innerHTML = `<div class="tools">${o.folder ? `In <code>${esc(o.folder)}</code>: edit one in ComfyUI and export (API) over it` : '<span class="warn">Set COMFYUI_DIR</span>'}
    <span class="sp"></span><button id="wfreload">Reload</button></div>`;
  $('#gal').innerHTML = used.map(f => `<section class="wf"><h3>${f.attention ? warn : ok} ${esc(f.label)} <small>${f.models} model${f.models === 1 ? '' : 's'}</small></h3>
    ${f.workflows.map(w => `<div class="wfrow"><b>${esc(w.name)}</b> ${w.error ? `${warn} ${esc(w.error)}` : w.missing.length ? '' : ok}
      ${w.missing.map(m => `<div class="miss">${warn} ${esc(m.kind)} <code>${esc(m.file)}</code> missing · ${dl(m.url, m.folder)}
        ${pick(m.have, `data-fix data-family="${esc(f.family)}" data-name="${esc(w.name)}" data-node="${esc(m.node)}" data-key="${esc(m.key)}"`)}</div>`).join('')}</div>`).join('')
      || `<div class="wfrow">${warn} no workflow</div>`}
    ${f.loras.length ? `<div class="wfrow">LoRAs: ${f.loras.map(l => l.file ? `${ok} ${esc(l.label)}` : `<div class="miss">${warn} ${esc(l.label)} <code>${esc(l.wanted)}</code> missing · ${dl(l.url, 'loras')}
      ${pick(l.have, `data-lorafix="${esc(l.wanted)}"`)}</div>`).join(' ')}</div>` : ''}
    </section>`).join('')
    + (unused.length ? `<p class="hint">No models yet: ${unused.map(f => esc(f.label)).join(', ')}</p>` : '')
    + (o.unknown_models.length ? `<details class="hint"><summary>${o.unknown_models.length} models of no known family</summary>${o.unknown_models.map(esc).join('<br>')}</details>` : '');
}
export function markWorkflows(o) { $('#wfwarn').hidden = !o.families.some(f => f.attention); }

$('#gal').addEventListener('change', async e => {
  const t = e.target;
  if ('fix' in t.dataset && t.value) { await jput('/api/workflows/file', { family: t.dataset.family, name: t.dataset.name, node: t.dataset.node, key: t.dataset.key, use: t.value }); return drawWorkflows(); }
  if (t.dataset.lorafix && t.value) { await jput('/api/workflows/lora', { wanted: t.dataset.lorafix, use: t.value }); return drawWorkflows(); }
});
$('#vtools').addEventListener('click', e => { if (e.target.id === 'wfreload') drawWorkflows(); });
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
  if (t === 'gallery') { drawFilters(); loadImages(); } else if (t === 'prompts') drawPrompts(); else if (t === 'workflows') drawWorkflows(); else drawNames();
}
document.querySelector('.tabs').addEventListener('click', e => { const b = e.target.closest('button'); if (b) showTab(b.dataset.tab); });
