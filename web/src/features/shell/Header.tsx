// The top bar: the tabs, a rescan's progress while it runs, and the tools: rescan, log, settings. New images are
// indexed and filed by the app on its own; the rescan is for what changed outside it.
import { client, ok } from '../../api/client';
import { useJobs } from '../../api/queries';
import { TABS } from '../../app/tabs';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { IconButton, type IconName, ProgressBar, toastError } from '../../ui';
import { queryClient } from '../../api/queries';
import { useJobToasts, LABEL } from './jobs';
import s from './Header.module.css';


export async function runJob(name: string, dryRun = false) {
  try {
    await ok(client.POST('/api/jobs/{name}', { params: { path: { name }, query: { dry_run: dryRun } } }));
    if (dryRun) useSession.getState().set({ log: true });
    queryClient.invalidateQueries({ queryKey: ['jobs'] });
  } catch (e) { toastError(e); }
}

export function Header() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set);
  const { data: job } = useJobs();
  const shown = useJobToasts(job);
  const running = !!job?.running && !job.auto;  // the app's own watch runs every few seconds: not shown
  const tool = (label: string, icon: IconName, onClick: (e: React.MouseEvent) => void, busy = false, disabled = false) =>
    <IconButton icon={icon} iconSize={20} size={36} label={label} onClick={onClick} disabled={disabled}
      className={busy ? `${s.busy} ${icon === 'scan' ? s.spin : ''}` : undefined} />;
  return (
    <header className={s.header}>
      <h1 className={s.brand}>ComfyShelf</h1>
      <nav className={s.tabs} role="tablist">
        {TABS.map(({ id, label, Badge }) => <button key={id} role="tab" data-tab={id} className={s.tab} aria-selected={tab === id} onClick={() => set({ tab: id })}>
          {label}{Badge && <Badge />}
        </button>)}
      </nav>
      <span className={s.spacer} />
      {shown && <span className={s.job}>{LABEL[job!.name!] || job!.name} {job!.done}/{job!.total || '…'}
        <ProgressBar w={120} value={job!.running ? (job!.total ? 100 * job!.done / job!.total : 0) : 100} /></span>}
      <span className={s.tools}>
        {tool('Rescan the library', 'scan', () => runJob('scan+move'), running && !job?.auto, running && !job?.auto)}
        {tool('Log', 'log', () => useSession.getState().set({ log: !useSession.getState().log }))}
        {tool('Settings', 'settings', () => useSession.getState().set({ settings: true }))}
      </span>
    </header>
  );
}
