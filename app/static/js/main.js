// Entry point: every module wires its own events on import; this starts the app.
import { st } from './state.js';
import { initLayout } from './layout.js';
import { loadFacets } from './filters.js';
import { showTab, markWorkflows } from './tabs.js';
import { api } from './util.js';
import { pollJobs } from './jobs.js';
import { pollComfy } from './comfy.js';
import { loadPrefs } from './prefs.js';
import './keys.js';

initLayout();
loadPrefs().catch(() => {}).then(loadFacets).then(() => showTab(st.tab));
pollJobs();
api('/api/workflows').then(markWorkflows).catch(() => {});  // the ⚠ on the Workflows tab
pollComfy();
