// Shelf jobs (scan, move): buttons, progress, log, and refreshing when one ends.
import { $, api } from './util.js';
import { st } from './state.js';
import { loadFacets } from './filters.js';
import { loadImages } from './gallery/view.js';

let wasRunning = false, pollT, lastFinished = null;
export async function pollJobs() {
  clearTimeout(pollT);
  let j; try { j = await api('/api/jobs'); } catch (e) { pollT = setTimeout(pollJobs, 3000); return; }
  const pct = j.total ? Math.round(100 * j.done / j.total) : 0;
  $('#jobtxt').textContent = j.running ? `${j.name}: ${j.done}/${j.total || '…'}` : j.error ? `${j.name} failed` : j.name ? `${j.name} done` : 'shelf idle';
  $('#jobbar').style.width = (j.running ? pct : j.name ? 100 : 0) + '%';
  ['#bScan', '#bPlan', '#bMove'].forEach(s => $(s).disabled = j.running);
  let txt = j.log.join('\n');
  if (!j.running && j.result && j.result.plan_preview) txt += '\n\nPLAN (first 300):\n' + j.result.plan_preview.map(m => `${m.src}\n   -> ${m.dst}`).join('\n');
  $('#logtxt').textContent = txt;
  // refresh when a job ends, including fast ones started by the server between two polls
  if (!j.running && (wasRunning || (j.finished && lastFinished !== null && j.finished !== lastFinished))) { await loadFacets(); if (st.tab === 'gallery') loadImages(false); }
  if (!j.running) lastFinished = j.finished || 0;
  wasRunning = j.running;
  pollT = setTimeout(pollJobs, j.running ? 700 : 3000);
}
async function run(name, dry) {
  try {
    await api(`/api/jobs/${encodeURIComponent(name)}${dry ? '?dry_run=true' : ''}`, { method: 'POST' });
    wasRunning = true; if (dry) $('#log').classList.add('open');
    setTimeout(pollJobs, 150);
  } catch (e) { $('#jobtxt').textContent = String(e.message).slice(0, 80); }
}
$('#bScan').onclick = () => run('scan');
$('#bPlan').onclick = () => run('move', true);
$('#bMove').onclick = () => { if (confirm('Move indexed images into the sorted folders? Every batch can be undone.')) run('move'); };
$('#bLog').onclick = () => $('#log').classList.toggle('open');
$('#bLogClose').onclick = () => $('#log').classList.remove('open');
