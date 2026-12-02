// Small helpers shared by every module.
export const $ = s => document.querySelector(s);
export const $$ = s => [...document.querySelectorAll(s)];
export const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const num = v => v == null ? 'NA' : (typeof v === 'number' && !Number.isInteger(v) ? String(+v.toFixed(3)) : String(v));
export const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, Math.round(v)));

export async function api(url, opt) {
  const r = await fetch(url, opt);
  if (!r.ok) throw new Error((await r.text()) || r.status);
  return r.json();
}
const send = method => (url, body, opt = {}) => api(url, { method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), ...opt });
export const jput = send('PUT');
export const jpost = send('POST');
export const errText = e => { try { return JSON.parse(e.message).detail || e.message; } catch (x) { return e.message; } };

// only the latest request of each kind counts: an older one is aborted and resolves to null
const latest = {};
export async function fresh(kind, url) {
  latest[kind]?.abort();
  const ctl = latest[kind] = new AbortController();
  try { const r = await api(url, { signal: ctl.signal }); return ctl === latest[kind] ? r : null; }
  catch (e) { if (e.name === 'AbortError') return null; throw e; }
}

let toastT;
export function toast(msg) {
  const t = $('#toast');
  t.textContent = msg; t.classList.add('open');
  clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('open'), 3500);
}
export async function copy(text, what) {
  try { await navigator.clipboard.writeText(String(text)); toast(what + ' copied'); } catch (e) { toast('Copy failed'); }
}

// close an overlay on a click outside its box, but only one that started outside too: selecting text
// and letting go outside the box isn't a click outside
export function closeOutside(overlay, close) {
  let down = false;
  overlay.addEventListener('mousedown', e => { down = e.target === overlay; });
  overlay.addEventListener('click', e => { if (e.target === overlay && down) close(); down = false; });
}

// a few words of your own on a model, LoRA or prompt (Models and Prompts tabs)
export const noteInput = (kind, name, note) => `<input class="note" data-note-kind="${kind}" data-name="${esc(name)}" value="${esc(note || '')}" maxlength="120" placeholder="note" title="${esc(note || '')}">`;
export async function saveNote(t) {
  await jput('/api/notes', { kind: t.dataset.noteKind, name: t.dataset.name, note: t.value });
  t.title = t.value.trim(); t.style.borderColor = 'var(--acc)';
}

// dragged onto ComfyUI's canvas, it opens what this URL serves (an image with its workflow, a job's workflow)
export function forComfy(e, path) {
  e.dataTransfer.setData('text/uri-list', new URL(path, location.origin).href);
}
export const jobWorkflowUrl = (id, name) => `/api/queue/${encodeURIComponent(id)}/workflow/${encodeURIComponent((name || id.slice(0, 8)).replace(/[\\/]/g, '-'))}.json`;

// a prompt alias, its category ("category/name") dimmed
export function aliasHtml(a) {
  const i = (a || '').indexOf('/');
  return i < 0 ? esc(a || '') : `<span class="acat">${esc(a.slice(0, i + 1))}</span>${esc(a.slice(i + 1))}`;
}
