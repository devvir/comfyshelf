// Entry point: every module wires its own events on import; this starts the app.
import { st } from './state.js';
import { initLayout } from './layout.js';
import { loadFacets } from './filters.js';
import { showTab } from './tabs.js';
import { pollJobs } from './jobs.js';
import { pollComfy } from './comfy.js';
import './keys.js';

initLayout();
loadFacets().then(() => showTab(st.tab));
pollJobs();
pollComfy();
