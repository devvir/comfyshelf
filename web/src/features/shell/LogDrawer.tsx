// The shelf's log (scans and moves), and a move preview's plan.
import { useJobs } from '../../api/queries';
import { useSession } from '../../store/session';
import { Drawer, Hint, TextBlock } from '../../ui';

export function LogDrawer() {
  const open = useSession(s => s.log), set = useSession(s => s.set);
  const { data: j } = useJobs();
  let text = (j?.log || []).join('\n');
  const plan = j && !j.running && j.result && 'plan_preview' in j.result ? j.result.plan_preview : undefined;
  if (plan) text += '\n\nPLAN (first 300):\n' + plan.map(m => `${m.src}\n   -> ${m.dst}`).join('\n');
  return (
    <Drawer opened={open} onClose={() => set({ log: false })} title="Library log">
      {/* (the log is of scans and moves, and starts again with the server: empty is not broken) */}
      {text ? <TextBlock maxHeight="calc(100vh - 90px)" follow>{text}</TextBlock> : <Hint>No scan or move has run since ComfyShelf started.</Hint>}
    </Drawer>
  );
}
