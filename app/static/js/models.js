// The Models tab: denoisers and LoRAs by family, VAEs and text encoders; short names, and which family a file is.
import { $, esc, api, jput, toast, noteInput, saveNote } from './util.js';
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

// a family's (or kind's) table, collapsible; columns of the same width in every group so they line up
const COLS = { denoisers: ['', '140px', '230px', '80px', '220px', '25%'], loras: ['', '230px', '80px', '220px', '30%'], others: ['', '30%', '220px', '30%'] };
const group = (sub, key, title, n, head, rows) => `<details class="mgroup" data-key="${esc(sub + ':' + key)}" ${st.openGroups.includes(sub + ':' + key) ? 'open' : ''}>
  <summary>${esc(title)} <small>${n}</small></summary><table class="list fixed"><colgroup>${COLS[sub].map(w => `<col${w ? ` style="width:${w}"` : ''}>`).join('')}</colgroup>
  <tr>${head.map(h => `<th>${h}</th>`).join('')}</tr>${rows}</table></details>`;

export async function drawModels() {
  st.modelsTab = st.modelsTab || 'denoisers';
  $('#vtools').innerHTML = `<div class="tools"><span class="seg">${SUB.map(([k, l]) => `<button data-sub="${k}" aria-pressed="${st.modelsTab === k}">${l}</button>`).join('')}</span>
    <span>Short name: used in folder names</span></div>`;
  let m; try { m = await api('/api/models'); } catch (e) { $('#gal').innerHTML = `<div class="warnbox">${esc(e.message)}</div>`; return; }
  if (st.tab !== 'models') return;
  const fams = Object.fromEntries(m.families);
  if (st.modelsTab === 'others') {
    $('#gal').innerHTML = m.others.map(g => group('others', g.kind, g.label, g.files.length, ['File', 'Used by', 'Short name', 'Note'],
      g.files.map(r => `<tr><td class="m" title="${esc(r.file)}">${esc(r.file)}</td>
      <td class="t">${r.used_by.map(esc).join(', ') || '<span style="color:var(--muted)">—</span>'}</td><td>${alias(g.kind, r)}</td><td>${noteInput(g.kind, r.short, r.note)}</td></tr>`).join(''))).join('');
    return;
  }
  const den = st.modelsTab === 'denoisers', groups = den ? m.denoisers : m.loras;
  const sub = st.modelsTab;
  $('#gal').innerHTML = groups.map(g => group(sub, g.key || '?', g.label, g.files.length,
    ['File', ...(den ? ['Kind'] : []), 'Family', 'Images', 'Short name', 'Note'], g.files.map(r => `<tr>
      <td class="m" title="${esc(r.file)}">${esc(base(r.file))}${r.file !== base(r.file) ? `<div class="dir">${esc(r.file.slice(0, -base(r.file).length))}</div>` : ''}</td>
      ${den ? `<td class="m">${esc(r.kind)}</td>` : ''}<td>${familyPick(r, fams)}</td><td class="m">${r.images}</td><td>${alias(den ? 'model' : 'lora', r)}</td><td>${noteInput(den ? 'model' : 'lora', r.short, r.note)}</td></tr>`).join(''))).join('')
    || '<p class="hint">Nothing in ComfyUI</p>';
}

$('#gal').addEventListener('toggle', e => {  // remember which groups are open
  const d = e.target.closest?.('.mgroup'); if (!d) return;
  st.openGroups = st.openGroups.filter(k => k !== d.dataset.key).concat(d.open ? [d.dataset.key] : []); save();
}, true);
$('#vtools').addEventListener('click', e => {
  const b = e.target.closest('[data-sub]'); if (!b || st.tab !== 'models') return;
  st.modelsTab = b.dataset.sub; save(); drawModels();
});
$('#gal').addEventListener('change', async e => {
  if (st.tab !== 'models') return;
  const t = e.target;
  if (t.dataset.familyOf !== undefined) { await jput('/api/models/family', { file: t.dataset.familyOf, family: t.value || null }); toast('Family set'); return drawModels(); }
  if (t.dataset.noteKind) return saveNote(t);
  if (t.dataset.kind) { await jput('/api/aliases', { kind: t.dataset.kind, name: t.dataset.name, alias: t.value }); t.style.borderColor = 'var(--acc)'; loadFacets(); }
});
