// The tabs: Gallery, Queue, Models, Workflows, Prompts.
import { $, $$ } from './util.js';
import { st, save } from './state.js';
import { drawFilters } from './filters.js';
import { loadImages } from './gallery/view.js';
import { drawPrompts } from './prompts.js';
import { drawModels } from './models.js';
import { drawWorkflows, markWorkflows } from './workflows.js';
import { drawQueue } from './queue.js';

export { markWorkflows };
const TABS = { gallery: () => { drawFilters(); loadImages(); }, prompts: drawPrompts, models: drawModels, workflows: drawWorkflows, queue: drawQueue };

export function showTab(t) {
  if (!TABS[t]) t = 'gallery';
  st.tab = t; save();
  $$('.tabs button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === t)));
  $('#main').classList.toggle('full', t !== 'gallery');
  $('#gal').innerHTML = '';
  TABS[t]();
}
document.querySelector('.tabs').addEventListener('click', e => { const b = e.target.closest('button'); if (b) showTab(b.dataset.tab); });
