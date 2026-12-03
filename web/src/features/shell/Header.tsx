// The top bar: the tabs, a running job's progress (only while it runs), and the tools: scan, move, log, settings.
import { ActionIcon, Progress, Tooltip } from '@mantine/core';
import { post } from '../../api/client';
import { useJobs, useStatus, useWorkflows } from '../../api/queries';
import { useSession } from '../../store/session';
import { useUi, type Tab } from '../../store/ui';
import { Icon } from '../../components/Icon';
import { showMenuAt } from '../../components/ContextMenu';
import { toastError } from '../../components/notify';
import { queryClient } from '../../api/queries';
import { useJobToasts, LABEL } from './jobs';
import s from './Header.module.css';

const TABS: [Tab, string][] = [['gallery', 'Gallery'], ['queue', 'Queue'], ['models', 'Models'], ['workflows', 'Workflows'], ['prompts', 'Prompts']];

export async function runJob(name: string, dryRun = false) {
  try {
    await post(`/api/jobs/${encodeURIComponent(name)}${dryRun ? '?dry_run=true' : ''}`);
    if (dryRun) useSession.getState().set({ log: true });
    queryClient.invalidateQueries({ queryKey: ['jobs'] });
  } catch (e) { toastError(e); }
}

function QueueCount() {
  const { data: st } = useStatus();
  if (!st) return null;
  if (!st.ok) return <Tooltip label={st.error || 'ComfyUI offline'}><span className={s.count} data-off>offline</span></Tooltip>;
  const q = st.running + st.pending;
  return q ? <Tooltip label={`${q} in ComfyUI's queue${st.ours ? `, ${st.ours} from here` : ''}${st.failed_24h ? ` · ${st.failed_24h} failed in 24 h` : ''}`}>
    <span className={s.count}>{q}</span></Tooltip> : null;
}

export function Header() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set);
  const { data: job } = useJobs();
  const attention = useWorkflows().data?.families.some(f => f.attention);
  const shown = useJobToasts(job);
  const running = !!job?.running;
  const tool = (label: string, icon: Parameters<typeof Icon>[0]['name'], onClick: (e: React.MouseEvent) => void, busy = false, disabled = false) =>
    <Tooltip label={label}><ActionIcon variant="subtle" color="gray" size={36} aria-label={label} onClick={onClick} disabled={disabled}
      className={busy ? `${s.busy} ${icon === 'scan' ? s.spin : ''}` : undefined}><Icon name={icon} size={20} /></ActionIcon></Tooltip>;
  return (
    <header className={s.header}>
      <h1 className={s.brand}>ComfyShelf</h1>
      <nav className={s.tabs} role="tablist">
        {TABS.map(([k, label]) => <button key={k} role="tab" className={s.tab} aria-selected={tab === k} onClick={() => set({ tab: k })}>
          {label}{k === 'queue' && <QueueCount />}{k === 'workflows' && attention && <Tooltip label="Needs attention"><span className="warn">⚠</span></Tooltip>}
        </button>)}
      </nav>
      <span className={s.spacer} />
      {shown && <span className={s.job}>{LABEL[job!.name!] || job!.name} {job!.done}/{job!.total || '…'}
        <Progress w={120} size="sm" value={job!.running ? (job!.total ? 100 * job!.done / job!.total : 0) : 100} /></span>}
      <span className={s.tools}>
        {tool('Scan for new images', 'scan', () => runJob('scan'), running && job?.name !== 'move', running)}
        {tool('Sort into folders', 'move', e => showMenuAt(e.currentTarget, [{ h: 'Sort into folders' },
          { label: 'Preview...', title: 'What would move where (in the log)', run: () => runJob('move', true) },
          { label: 'Move now...', run: () => { if (confirm('Move indexed images into the sorted folders? Every batch can be undone.')) runJob('move'); } }]),
          running && job?.name !== 'scan', running)}
        {tool('Log', 'log', () => useSession.getState().set({ log: !useSession.getState().log }))}
        {tool('Settings', 'settings', () => useSession.getState().set({ settings: true }))}
      </span>
    </header>
  );
}
