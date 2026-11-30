// The Models tab: denoisers and LoRAs by family, VAEs and text encoders; short names, and which family a file is.
import { $, esc, api, jput, toast } from './util.js';
import { st, save } from './state.js';
import { loadFacets } from './filters.js';

const SUB = [['denoisers', 'Denoisers'], ['loras', 'LoRAs'], ['others', 'Others']];
const base = f => f.replace(/^.*[\\/]/, '');

function familyPick(r, fams) {
  const auto = r.source && r.source !== 'set' ? `${r.family ? fams[r.family] || r.family : '?'} (${r.source})` : 'unknown';
  const opts = [['', `auto: ${r.source === 'set' ? 'reset' : auto}`], ...Object.entries(fams), ['none', 'Not a model']];
  const cur = r.source === 'set' ? r.family : '';
  return `<select data-family-of="${esc(r.file)}">${opts.map(([v, l]) => `<option value="${esc(v)}" ${v === cur ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
}
const alias = (kind, r) => `<input data-kind="${kind}" data-name="${esc(r.short)}" value="${esc(r.alias)}" placeholder="${esc(r.short)}">`;

export async function drawModels() {
  st.modelsTab = st.modelsTab || 'denoisers';
  $('#vtools').innerHTML = `<div class="tools"><span class="seg">${SUB.map(([k, l]) => `<button data-sub="${k}" aria-pressed="${st.modelsTab === k}">${l}</button>`).join('')}</span>
    <span>Short name: used in folder names</span></div>`;
  let m; try { m = await api('/api/models'); } catch (e) { $('#gal').innerHTML = `<div class="warnbox">${esc(e.message)}</div>`; return; }
  if (st.tab !== 'models') return;
  const fams = Object.fromEntries(m.families);
  if (st.modelsTab === 'others') {
    $('#gal').innerHTML = m.others.map(g => `<h3 class="ptitle">${esc(g.label)} <small>${g.files.length}</small></h3>
      <table class="list"><tr><th>File</th><th>Used by</th><th>Short name</th></tr>${g.files.map(r => `<tr><td class="m" title="${esc(r.file)}">${esc(r.file)}</td>
      <td class="t">${r.used_by.map(esc).join(', ') || '<span style="color:var(--muted)">—</span>'}</td><td>${alias(g.kind, r)}</td></tr>`).join('')}</table>`).join('');
    return;
  }
  const den = st.modelsTab === 'denoisers', groups = den ? m.denoisers : m.loras;
  $('#gal').innerHTML = groups.map(g => `<h3 class="ptitle">${esc(g.label)} <small>${g.files.length}</small></h3>
    <table class="list"><tr><th>File</th>${den ? '<th>Kind</th>' : ''}<th>Family</th><th>Images</th><th>Short name</th></tr>${g.files.map(r => `<tr>
      <td class="m" title="${esc(r.file)}">${esc(base(r.file))}${r.file !== base(r.file) ? `<div class="dir">${esc(r.file.slice(0, -base(r.file).length))}</div>` : ''}</td>
      ${den ? `<td class="m">${esc(r.kind)}</td>` : ''}<td>${familyPick(r, fams)}</td><td class="m">${r.images}</td><td>${alias(den ? 'model' : 'lora', r)}</td></tr>`).join('')}</table>`).join('')
    || '<p class="hint">Nothing in ComfyUI</p>';
}

$('#vtools').addEventListener('click', e => {
  const b = e.target.closest('[data-sub]'); if (!b || st.tab !== 'models') return;
  st.modelsTab = b.dataset.sub; save(); drawModels();
});
$('#gal').addEventListener('change', async e => {
  if (st.tab !== 'models') return;
  const t = e.target;
  if (t.dataset.familyOf !== undefined) { await jput('/api/models/family', { file: t.dataset.familyOf, family: t.value || null }); toast('Family set'); return drawModels(); }
  if (t.dataset.kind) { await jput('/api/aliases', { kind: t.dataset.kind, name: t.dataset.name, alias: t.value }); t.style.borderColor = 'var(--acc)'; loadFacets(); }
});
