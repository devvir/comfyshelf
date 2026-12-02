// Prompt aliases: inline editing in the lists, the dialog, and saving.
import { $, jput, toast, closeOutside } from './util.js';
import { st, save } from './state.js';
import { loadFacets, drawFilters } from './filters.js';
import { modal, loadModalList, drawModalList } from './modal.js';
import { loadImages } from './gallery/view.js';

export const findPrompt = v => [...(st.facets?.prompt.items || []), ...st.modalItems].flatMap(p => [p, ...(p.children || [])]).find(p => p.value === v);
// prompt categories shown open (several at once, kept between visits)
export const catOpen = {
  has: c => st.openCats.includes(c),
  add(c) { if (!this.has(c)) { st.openCats.push(c); save(); } },
  delete(c) { const i = st.openCats.indexOf(c); if (i < 0) return false; st.openCats.splice(i, 1); save(); return true; },
};

// oldValues: the sidebar values these prompts had, so a selected entry that merged or split stays selected
export async function saveAlias(hashes, alias, oldValues = []) {
  const r = await jput('/api/prompts', { hashes, alias });
  const sel = st.f.prompt || [];
  if (oldValues.some(v => sel.includes(v))) {
    st.f.prompt = sel.filter(v => !oldValues.includes(v)).concat(r.alias ? ['alias:' + r.alias] : hashes);
    save();
  }
  await loadFacets();
  if (modal.key) loadModalList();
  loadImages(false);
  return r;
}

// a category renamed: every alias in it, and the selection follows
export async function saveCategory(old, name) {
  const r = await jput('/api/prompt-categories', { old, new: name });
  const to = v => v === 'cat:' + old ? (r.category ? 'cat:' + r.category : null)
    : v.startsWith(`alias:${old}/`) ? `alias:${r.category ? r.category + '/' : ''}${v.slice(old.length + 7)}` : v;
  if (st.f.prompt) { st.f.prompt = st.f.prompt.map(to).filter(Boolean); save(); }
  if (catOpen.delete(old) && r.category) catOpen.add(r.category);
  await loadFacets();
  if (modal.key) loadModalList();
  if (st.tab === 'gallery') loadImages(false);  // from the Prompts tab: it redraws itself
  return r;
}

export function editAlias(el) {
  const o = findPrompt(el.dataset.v);
  const lbl = el.querySelector('.lbl');
  if (!o || !lbl) return;
  el.querySelector('.tag')?.remove();
  const inp = document.createElement('input');
  inp.className = 'ainput'; inp.value = o.alias || '';
  inp.placeholder = o.category ? 'category' : o.members > 1 ? 'alias for these prompts' : 'alias for #' + o.hashes[0].slice(0, 8);
  inp.setAttribute('list', 'aliaslist'); inp.setAttribute('aria-label', 'Prompt alias');
  lbl.replaceWith(inp); inp.focus(); inp.select();
  let done = false;
  const finish = async keep => {
    if (done) return; done = true;
    const alias = inp.value.trim();
    if (!keep || alias === (o.alias || '')) { drawFilters(); if (modal.key) drawModalList(); return; }
    if (o.category) return saveCategory(o.alias, alias);
    await saveAlias(o.hashes, alias, [o.value]);
  };
  inp.addEventListener('keydown', ev => { ev.stopPropagation(); if (ev.key === 'Enter') finish(true); if (ev.key === 'Escape') finish(false); });
  inp.addEventListener('blur', () => finish(true));
}

// the dialog version, for selections in the gallery
export const dialogOpen = () => $('#dlg').classList.contains('open');
export function closeDialog() { $('#dlg').classList.remove('open'); $('#dok').onclick = $('#dcancel').onclick = $('#dinput').onkeydown = null; }
// saver: how to save, when not the gallery's way (the queue names its jobs' prompts)
export function aliasDialog(hashes, current, text, oldValues, saver = a => saveAlias(hashes, a, oldValues)) {
  $('#dtitle').textContent = hashes.length > 1 ? `Name ${hashes.length} prompts` : 'Name prompt';
  $('#dtext').textContent = text;
  $('#dinput').value = current || '';
  $('#dlg').classList.add('open');
  $('#dinput').focus(); $('#dinput').select();
  const ok = async () => { const a = $('#dinput').value.trim(); closeDialog(); const r = await saver(a); toast(r.alias ? `Named “${r.alias}”` : 'Alias removed'); };
  $('#dok').onclick = ok; $('#dcancel').onclick = closeDialog;
  $('#dinput').onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') ok(); if (e.key === 'Escape') closeDialog(); };
}
closeOutside($('#dlg'), closeDialog);

// what the alias dialog needs for the prompts of some images
export function nameImages(items) {
  const sel = items.filter(x => x.prompt_hash);
  if (!sel.length) return toast('No prompts in the selection');
  const hashes = [...new Set(sel.map(x => x.prompt_hash))], aliases = [...new Set(sel.map(x => x.prompt_alias || ''))];
  const oldValues = [...new Set(sel.map(x => x.prompt_alias ? 'alias:' + x.prompt_alias : x.prompt_hash))];
  aliasDialog(hashes, aliases.length === 1 ? aliases[0] : '', `${items.length} image${items.length > 1 ? 's' : ''}, ${hashes.length} prompt${hashes.length > 1 ? 's' : ''}`, oldValues);
}
