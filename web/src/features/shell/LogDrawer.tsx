// The shelf's log (scans and moves), and a move preview's plan.
import { useJobs } from '../../api/queries';
import { useSession } from '../../store/session';
import { Drawer } from '../../ui';

export function LogDrawer() {
  const open = useSession(s => s.log), set = useSession(s => s.set);
  const { data: j } = useJobs();
  let text = (j?.log || []).join('\n');
  const plan = j && !j.running ? j.result?.plan_preview as { src: string; dst: string }[] | undefined : undefined;
  if (plan) text += '\n\nPLAN (first 300):\n' + plan.map(m => `${m.src}\n   -> ${m.dst}`).join('\n');
  return (
    <Drawer opened={open} onClose={() => set({ log: false })} title="Job log">
      <pre style={{ margin: 0, font: '12px/1.5 var(--cs-mono)', whiteSpace: 'pre-wrap', color: '#cfd4dc' }}>{text}</pre>
    </Drawer>
  );
}
