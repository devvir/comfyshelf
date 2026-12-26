// The status bar's own items: a rescan's progress while it runs, and the buttons that open the logs.
import { useJobs } from '../../api/queries';
import { logs, openLog } from '../../app/logs';
import type { StatusDef } from '../../app/status';
import { useRoot } from '../../app/who';
import { useSession } from '../../store/session';
import { Button, ProgressBar } from '../../ui';
import { LABEL, useJobShown } from './jobs';
import s from './StatusBar.module.css';

function LibraryJob() {
  const { data: job } = useJobs();
  if (!useJobShown(job) || !job) return null;
  return <span className={s.item}>{LABEL[job.name!] || job.name} {job.done}/{job.total || '…'}
    <ProgressBar w={100} value={job.running ? (job.total ? 100 * job.done / job.total : 0) : 100} /></span>;
}

function Logs() {
  const open = useSession(x => x.log), root = useRoot();
  return <span className={s.item}>{logs.use().filter(l => !l.root || root).map(l =>
    <Button key={l.id} size="compact-xs" tone="ghost" aria-pressed={open === l.id} onClick={() => openLog(l.id)}>{l.label}</Button>)}</span>;
}

export const status: StatusDef[] = [
  { id: 'library-job', order: 20, side: 'start', View: LibraryJob, phone: 'line' },
  { id: 'logs', order: 90, side: 'end', View: Logs, phone: 'off' },  // a phone's logs are pages beside its status page
];
