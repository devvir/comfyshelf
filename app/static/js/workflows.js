// The Workflows tab: ComfyShelf's workflow per model family, and what needs fixing.
import { $, esc, api, jput } from './util.js';
import { st } from './state.js';

// ComfyShelf's workflow per model family, and what needs fixing
export async function drawWorkflows() {
  $('#vtools').innerHTML = '<div class="tools">Loading…</div>';
  let o; try { o = await api('/api/workflows'); } catch (e) { $('#vtools').innerHTML = `<div class="tools warnbox">${esc(e.message)}</div>`; return; }
  markWorkflows(o);
  if (st.tab !== 'workflows') return;
  const ok = '<span class="ok">✓</span>', warn = '<span class="warn">⚠</span>';
  const pick = (have, attrs) => `<select ${attrs}><option value="">or use one of yours…</option>${have.map(h => `<option value="${esc(h)}">${esc(h)}</option>`).join('')}</select>`;
  // when the download's file name says nothing (diffusion_pytorch_model.safetensors), say what to save it as
  const dl = (url, folder, file) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">download</a>${
    file && url.split('?')[0].endsWith('.safetensors') && !url.split('?')[0].endsWith('/' + file) ? ` as <code>${esc(file)}</code>` : ''}${folder ? ` to models/${esc(folder)}` : ''}` : '';
  const key = f => f.label.replace(/[.\-_]/g, ' ');  // A-Z, numbers as numbers: Flux, Flux.2, Flux.2 Klein, Flux 3
  const az = o.families.slice().sort((a, b) => key(a).localeCompare(key(b), undefined, { numeric: true, sensitivity: 'base' }));
  const used = az.filter(f => f.models), unused = az.filter(f => !f.models);
  $('#vtools').innerHTML = `<div class="tools">${o.folder ? `In <code>${esc(o.folder)}</code>: edit one in ComfyUI and export (API) over it` : '<span class="warn">Set COMFYUI_DIR</span>'}
    <span class="sp"></span><button id="wfreload">Reload</button></div>`;
  const wfRow = (f, w) => `<div class="wfrow"><b>${esc(w.name)}</b> <small class="muted">${esc(w.kind || '')}${w.kind ? ` · ${w.models} model${w.models === 1 ? '' : 's'}` : ''}</small>
      ${w.error ? `${warn} ${esc(w.error)}` : w.missing.length ? '' : w.models ? ok : ''}
      ${w.missing.map(m => `<div class="miss">${warn} ${esc(m.kind)} <code>${esc(m.file)}</code> missing · ${dl(m.url, m.folder, m.file)}
        ${pick(m.have, `data-fix data-family="${esc(f.family)}" data-name="${esc(w.name)}" data-node="${esc(m.node)}" data-key="${esc(m.key)}"`)}</div>`).join('')}</div>`;
  const note = f => f.note ? ` <small class="muted">${esc(f.note)}</small>` : '';
  $('#gal').innerHTML = used.map(f => `<section class="wf"><h3>${f.attention ? warn : ok} ${esc(f.label)}${note(f)} <small>${f.models} model${f.models === 1 ? '' : 's'}</small></h3>
    ${f.workflows.map(w => wfRow(f, w)).join('') || `<div class="wfrow">${warn} no workflow</div>`}
    ${f.loras.length ? `<div class="wfrow">LoRAs: ${f.loras.map(l => l.file ? `${ok} ${esc(l.label)}` : `<div class="miss">${warn} ${esc(l.label)} <code>${esc(l.wanted)}</code> missing · ${dl(l.url, 'loras', l.wanted)}
      ${pick(l.have, `data-lorafix="${esc(l.wanted)}"`)}</div>`).join(' ')}</div>` : ''}
    </section>`).join('')
    + (unused.length ? `<h3 class="ptitle">Not installed <small class="muted">models go in a <code>${esc('<Family>')}/</code> subfolder</small></h3>
      <table class="catalog">${unused.map(f => `<tr><td><b>${esc(f.label)}</b>${note(f)}</td>
        <td class="muted">${f.recipes.map(esc).join(', ')}</td>
        <td>${f.get.url ? `<a href="${esc(f.get.url)}" target="_blank" rel="noopener">${esc(f.get.file)}</a>` : `<code>${esc(f.get.file)}</code>`}</td></tr>`).join('')}</table>` : '');
}
export function markWorkflows(o) { $('#wfwarn').hidden = !o.families.some(f => f.attention); }

$('#gal').addEventListener('change', async e => {
  const t = e.target;
  if ('fix' in t.dataset && t.value) { await jput('/api/workflows/file', { family: t.dataset.family, name: t.dataset.name, node: t.dataset.node, key: t.dataset.key, use: t.value }); return drawWorkflows(); }
  if (t.dataset.lorafix && t.value) { await jput('/api/workflows/lora', { wanted: t.dataset.lorafix, use: t.value }); return drawWorkflows(); }
});
$('#vtools').addEventListener('click', e => { if (e.target.id === 'wfreload') drawWorkflows(); });
