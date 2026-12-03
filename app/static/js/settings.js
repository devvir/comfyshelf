// The settings window (gear, top right): every setting by group; a change is saved and applied at once.
import { $, esc, jput, errText, closeOutside } from './util.js';
import { P, PREFS, loadPrefs } from './prefs.js';
import { loadFacets } from './filters.js';
import { loadImages } from './gallery/view.js';
import { pollComfy } from './comfy.js';
import { st } from './state.js';

export const setOpen = () => $('#set').classList.contains('open');
const shown = (p, v) => p.kind === 'names' || p.kind === 'cuts' ? v.join(', ') : String(v);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function field(p) {
  const id = 's_' + p.key, v = p.value;
  if (p.kind === 'bool') return `<label class="switch"><input id="${id}" type="checkbox" ${v ? 'checked' : ''}><i></i></label>`;
  if (p.kind === 'select') return `<select id="${id}">${p.options.map(o => `<option value="${o}" ${o === v ? 'selected' : ''}>${o}×</option>`).join('')}</select>`;
  if (p.kind === 'int' || p.kind === 'float')
    return `<input id="${id}" type="number" value="${v}" step="${p.kind === 'int' ? 1 : 0.05}" ${p.min != null ? `min="${p.min}"` : ''} ${p.max != null ? `max="${p.max}"` : ''}>`;
  return `<input id="${id}" type="text" value="${esc(shown(p, v))}" autocomplete="off" spellcheck="false">`;
}

function draw() {
  const groups = [...new Set(PREFS.map(p => p.group))];
  $('#sbody').innerHTML = groups.map(g => `<section><h3>${esc(g)}</h3>${PREFS.filter(p => p.group === g).map(p => `
    <div class="row" data-key="${p.key}">
      <label for="s_${p.key}">${esc(p.label)}</label>
      <div class="val">${field(p)}<button class="ghost reset" title="Back to ${esc(shown(p, p.default))}" ${same(p.value, p.default) ? 'hidden' : ''}>Default</button></div>
      <small class="hint">${esc(p.hint)}</small>
    </div>`).join('')}</section>`).join('');
}

export async function openSettings() {
  await loadPrefs();
  draw();
  $('#set').classList.add('open');
  $('#sbody input,#sbody select')?.focus();
}
export function closeSettings() { $('#set').classList.remove('open'); }

// what else changes on screen when a setting does
const APPLY = {
  sidebar_prompts: () => loadFacets(), category_names: () => loadFacets(),
  star_cuts: () => { loadFacets(); if (st.tab === 'gallery') loadImages(false); },
  comfy_url: () => pollComfy(),
};

async function save(row, value) {
  const p = PREFS.find(x => x.key === row.dataset.key), hint = row.querySelector('.hint');
  try {
    const r = await jput('/api/prefs', { key: p.key, value });
    p.value = P[p.key] = r.value;
    const el = $('#s_' + p.key);
    if (el.type === 'checkbox') el.checked = r.value; else el.value = el.tagName === 'SELECT' ? r.value : shown(p, r.value);  // as stored (tidied, or the default)
    row.querySelector('.reset').hidden = same(r.value, p.default);
    row.classList.remove('bad'); row.classList.add('ok'); hint.textContent = 'Saved';
    setTimeout(() => { row.classList.remove('ok'); if (!row.classList.contains('bad')) hint.textContent = p.hint; }, 1200);
    APPLY[p.key]?.();
  } catch (e) {
    row.classList.remove('ok'); row.classList.add('bad'); hint.textContent = errText(e);
  }
}

$('#sbody').addEventListener('change', e => {
  const row = e.target.closest('.row'); if (!row) return;
  save(row, e.target.type === 'checkbox' ? e.target.checked : e.target.value);
});
$('#sbody').addEventListener('click', e => {
  if (!e.target.matches('.reset')) return;
  save(e.target.closest('.row'), null);
});
$('#sclose').onclick = closeSettings;
closeOutside($('#set'), closeSettings);
