// Shelf jobs (scan, move): the tool buttons, progress while one runs, a toast when it ends, the log.
import { $, api, toast, errText } from './util.js';
import { st } from './state.js';
import { loadFacets } from './filters.js';
import { loadImages } from './gallery/view.js';
import { showCtx } from './menu.js';
import { icon } from './icons.js';
import { openSettings } from './settings.js';

const LABEL = { scan: 'Scanning', move: 'Moving', 'scan+move': 'Scan + move' }, DONE = { scan: 'Scan', move: 'Move', 'scan+move': 'Scan + move' };
let wasRunning = false, pollT, hideT, lastFinished = null;

// what a finished job did, in a few words ('' when nothing changed)
function summary(j) {
  if (j.error) return `${DONE[j.name] || j.name} failed: ${j.error}`;
  const r = j.result || {}, scan = j.name === 'scan' ? r : r.scan, move = j.name === 'move' ? r : r.move;
  const n = (k, word) => k ? `${k} ${word}` : '';
  const parts = scan ? [n(scan.new, 'new'), n(scan.moved, 'found moved'), n(scan.missing, 'gone'), n(scan.changed, 'changed'), n(scan.errors, 'unreadable')] : [];
  if (move?.dry_run) parts.push(`${move.planned} to move (see the log)`);
  else if (move) parts.push(n(move.moved, 'sorted'), n(move.failed, 'not moved'));
  return parts.filter(Boolean).join(', ');
}

export async function pollJobs() {
  clearTimeout(pollT);
  let j; try { j = await api('/api/jobs'); } catch (e) { pollT = setTimeout(pollJobs, 3000); return; }
  const pct = j.total ? Math.round(100 * j.done / j.total) : 0;
  $('#bScan').disabled = $('#bMove').disabled = j.running;
  $('#bScan').classList.toggle('busy', j.running && j.name !== 'move');
  $('#bMove').classList.toggle('busy', j.running && j.name !== 'scan');
  if (j.running) {  // progress only while it runs
    clearTimeout(hideT);
    $('#job').hidden = false;
    $('#jobtxt').textContent = `${LABEL[j.name] || j.name} ${j.done}/${j.total || '…'}`;
    $('#jobbar').style.width = pct + '%';
  }
  let txt = j.log.join('\n');
  if (!j.running && j.result && j.result.plan_preview) txt += '\n\nPLAN (first 300):\n' + j.result.plan_preview.map(m => `${m.src}\n   -> ${m.dst}`).join('\n');
  $('#logtxt').textContent = txt;
  // ended (also fast ones started by the server between two polls): refresh; say what it did
  if (!j.running && (wasRunning || (j.finished && lastFinished !== null && j.finished !== lastFinished))) {
    $('#jobbar').style.width = '100%';
    hideT = setTimeout(() => { $('#job').hidden = true; }, 1500);
    const said = summary(j);
    if (said || !j.auto) toast(said || `${DONE[j.name] || j.name}: nothing new`);  // the app's own scans speak only when they found something
    await loadFacets(); if (st.tab === 'gallery') loadImages(false);
  }
  if (!j.running) lastFinished = j.finished || 0;
  wasRunning = j.running;
  pollT = setTimeout(pollJobs, j.running ? 700 : 3000);
}

async function run(name, dry) {
  try {
    await api(`/api/jobs/${encodeURIComponent(name)}${dry ? '?dry_run=true' : ''}`, { method: 'POST' });
    wasRunning = true; if (dry) $('#log').classList.add('open');
    setTimeout(pollJobs, 150);
  } catch (e) { toast(errText(e)); }
}

for (const [id, name] of [['#bScan', 'scan'], ['#bMove', 'move'], ['#bLog', 'log'], ['#bSet', 'settings']]) $(id).innerHTML = icon(name);
$('#bScan').onclick = () => run('scan');
$('#bMove').onclick = e => {
  const r = e.currentTarget.getBoundingClientRect();
  showCtx(r.right - 200, r.bottom + 6, [{ h: 'Sort into folders' },
    { label: 'Preview...', title: 'What would move where (in the log)', run: () => run('move', true) },
    { label: 'Move now...', run: () => { if (confirm('Move indexed images into the sorted folders? Every batch can be undone.')) run('move'); } }]);
};
$('#bLog').onclick = () => $('#log').classList.toggle('open');
$('#bLogClose').onclick = () => $('#log').classList.remove('open');
$('#bSet').onclick = openSettings;
