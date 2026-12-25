// The library's log in the bottom panel: what the scans and moves did, and a move preview's plan. It starts again
// with the server, so an empty log is not a broken one.
import { useJobs } from '../../api/queries';
import type { LogDef } from '../../app/logs';
import { Hint, TextBlock } from '../../ui';

function LibraryLog() {
  const { data: j } = useJobs();
  let text = (j?.log || []).join('\n');
  const plan = j && !j.running && j.result && 'plan_preview' in j.result ? j.result.plan_preview : undefined;
  if (plan) text += '\n\nPLAN (first 300):\n' + plan.map(m => `${m.src}\n   -> ${m.dst}`).join('\n');
  return text ? <TextBlock fill follow>{text}</TextBlock> : <Hint>No scan or move has run since ComfyShelf started.</Hint>;
}

export const logs: LogDef[] = [{ id: 'library', label: 'Library log', order: 10, View: LibraryLog }];
