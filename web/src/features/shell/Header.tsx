// The top bar: the tabs, a rescan's progress while it runs, the downloads while there are any, and the tools:
// rescan, log, settings. New images are
// indexed and filed by the app on its own; the rescan is for what changed outside it.
import { K } from '../../api/keys';
import { client, ok } from '../../api/client';
import { useJobs } from '../../api/queries';
import { BAR_TABS, TOOL_TABS } from '../../app/tabs';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { IconButton, type IconName, ProgressBar, toastError } from '../../ui';
import { queryClient } from '../../api/queries';
import { useJobToasts, LABEL } from './jobs';
import { switchProfile, useAccess } from '../access/AccessGate';
import { DownloadsButton } from '../downloads/DownloadsButton';
import { MachineLoad } from '../machine/Load';
import { showMenuAt, type MenuEntry } from '../../ui';
import s from './Header.module.css';


/** Who is signed in and in which space; a menu to switch spaces (when there are several) and to sign out.
 * Nothing shows for root alone on a machine with no password: the page as it always was. */
function Space() {
  const { data } = useAccess();
  if (!data?.user || (!data.protected && data.profiles.length < 2)) return null;
  const several = data.profiles.length > 1;
  const entries: MenuEntry[] = [
    ...(several ? [{ h: 'Space' } as MenuEntry, ...data.profiles.map(p => ({
      label: p.own && p.owner !== data.user!.name ? `${p.owner}'s space` : p.name, on: p.id === data.profile?.id, run: () => void switchProfile(p.id) })), '-' as const] : []),
    { label: 'Sign out', run: async () => { await ok(client.POST('/api/access/sign-out')); await queryClient.invalidateQueries(); } },
  ];
  return <button type="button" className={s.space} aria-label={several ? 'Switch space' : 'Signed in'} title={several ? 'Switch space' : 'Signed in'} onClick={e => showMenuAt(e.currentTarget, entries)}>
    <span className={s.who}>{data.user.name}</span>{several && <span className={s.in}> · {data.profile?.name}{data.profile && !data.can_add ? ' (view and delete)' : ''}</span>} ▾
  </button>;
}


export async function runJob(name: string, dryRun = false) {
  try {
    await ok(client.POST('/api/jobs/{name}', { params: { path: { name }, query: { dry_run: dryRun } } }));
    if (dryRun) useSession.getState().set({ log: true });
    queryClient.invalidateQueries({ queryKey: [K.jobs] });
  } catch (e) { toastError(e); }
}

export function Header() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set);
  const { data: job } = useJobs();
  const { data: access } = useAccess();
  const root = !access?.user || access.user.role === 'root';  // scanning and moving work on every space's files: root's
  const shown = useJobToasts(job);
  const running = !!job?.running && !job.auto;  // the app's own watch runs every few seconds: not shown
  const tool = (label: string, icon: IconName, onClick: (e: React.MouseEvent) => void, busy = false, disabled = false) =>
    <IconButton icon={icon} iconSize={20} size={36} label={label} onClick={onClick} disabled={disabled}
      className={busy ? `${s.busy} ${icon === 'scan' ? s.spin : ''}` : undefined} />;
  return (
    <header className={s.header}>
      <h1 className={s.brand}>ComfyShelf</h1>
      <nav className={s.tabs} role="tablist">
        {BAR_TABS.map(({ id, label, Badge }) => <button key={id} role="tab" data-tab={id} className={s.tab} aria-selected={tab === id} onClick={() => set({ tab: id })}>
          {label}{Badge && <Badge />}
        </button>)}
      </nav>
      <span className={s.spacer} />
      {shown && <span className={s.job}>{LABEL[job!.name!] || job!.name} {job!.done}/{job!.total || '…'}
        <ProgressBar w={120} value={job!.running ? (job!.total ? 100 * job!.done / job!.total : 0) : 100} /></span>}
      <MachineLoad />
      <DownloadsButton />
      <Space />
      <span className={s.tools}>
        {root && tool('Rescan the library', 'scan', () => runJob('scan+move'), running && !job?.auto, running && !job?.auto)}
        {TOOL_TABS.map(t => <IconButton key={t.id} icon={t.icon} iconSize={20} size={36} label={t.label} data-tab={t.id}
          aria-pressed={tab === t.id} onClick={() => set({ tab: t.id })} />)}
        {tool('Log', 'log', () => useSession.getState().set({ log: !useSession.getState().log }))}
        {tool('Settings', 'settings', () => useSession.getState().set({ settings: true }))}
      </span>
    </header>
  );
}
