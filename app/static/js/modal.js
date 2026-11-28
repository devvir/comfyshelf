// "All values" modal of one filter, searched on the server.
import { $, fresh } from './util.js';
import { st, LABELS } from './state.js';
import { itemHtml, loadFacets } from './filters.js';

export const modal = { key: null, unnamed: false };
let mt;

export function openModal(k, unnamed) {
  modal.key = k; modal.unnamed = !!unnamed;
  $('#mtitle').textContent = LABELS[k];
  $('#msearch').value = '';
  $('#mhint').textContent = k === 'prompt' ? 'Double-click: name it' : '';
  $('#modal').classList.add('open');
  $('#msearch').focus();
  loadModalList();
}
export function closeModal() { modal.key = null; st.modalItems = []; $('#modal').classList.remove('open'); loadFacets(); }

export async function loadModalList() {
  const k = modal.key; if (!k) return;
  $('#mlist').classList.add('busy');
  const p = new URLSearchParams({ q: $('#msearch').value.trim() }); if (modal.unnamed) p.set('unnamed', 'true');
  const r = await fresh('modal', `/api/facets/${k}?` + p);
  if (!r || k !== modal.key) return;
  st.modalItems = r.items; st.modalTotal = r.total;
  drawModalList();
}
export function drawModalList() {
  const k = modal.key, list = $('#mlist');
  list.classList.remove('busy');
  list.className = k === 'prompt' ? 'plist' : 'chips';
  list.dataset.list = k;
  list.innerHTML = st.modalItems.map(o => itemHtml(k, o, true)).join('') || '<small style="color:var(--muted)">no match</small>';
  if (st.modalTotal > st.modalItems.length) list.insertAdjacentHTML('beforeend', `<small style="color:var(--muted)">${st.modalTotal - st.modalItems.length} more: refine the search</small>`);
  $('#munnamed').innerHTML = k === 'prompt' ? `<button class="chip ${modal.unnamed ? 'on' : ''}" id="mun">Unnamed only</button>` : '';
  $('#mcount').textContent = `${(st.f[k] || []).length} selected`;
}
$('#msearch').addEventListener('input', () => { clearTimeout(mt); $('#mlist').classList.add('busy'); mt = setTimeout(loadModalList, 200); });
$('#munnamed').addEventListener('click', () => { modal.unnamed = !modal.unnamed; loadModalList(); });
$('#mclose').onclick = closeModal;
$('#modal').addEventListener('click', e => { if (e.target.id === 'modal') closeModal(); });
