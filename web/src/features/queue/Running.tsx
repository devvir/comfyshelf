// A running job in the Queue: a line that fills as the job goes on, and what else there is to know of it when opened.
import { useEffect, useState } from 'react';
import type { QueueJob } from '../../api/types';
import { dragToComfy, jobWorkflowUrl } from '../../lib/comfy';
import { dur } from '../../lib/format';
import { session } from '../../store/session';
import { useUi } from '../../store/ui';
import { AliasText, Button, dragGhost, IconButton, type Mark, Tag, usePhone, WorkCard } from '../../ui';
import { taskMenu } from '../preview/comfy';
import s from './Running.module.css';

export const promptOf = (j: QueueJob) => j.prompt_alias || j.positive || '';
export const lorasOf = (j: QueueJob) => (j.loras || []).map(l => l.name + (l.strength != null && l.strength !== 1 ? ` ${l.strength}` : '')).join(', ');
export const settingsOf = (j: QueueJob) => [j.steps != null && `${j.steps} steps`, j.cfg != null && `cfg ${j.cfg}`, j.sampler, j.scheduler].filter(Boolean).join(' · ');

/** A job's side panel (its settings, its picture while it is generated), from its row. */
export const Panel = ({ id }: { id: string }) => <IconButton icon="details" label="Side panel" size={26} iconSize={16}
  onClick={e => { e.stopPropagation(); session().set({ detail: { kind: 'task', id } }); }} onDoubleClick={e => e.stopPropagation()} />;

const RETRY = ['First retry', 'Second retry', 'Third retry'];  // a running job on another try, by how many it had

// what a job does and why it was taken ahead of others, as icons: by the words the server says (generate.task_of and
// the templates' names; dispatch.py). One not known here has a plain mark, with its words on it all the same
const TASKS: [RegExp, Mark['icon']][] = [[/^inspect/i, 'inspect'], [/^canvas/i, 'canvas'], [/enhance|upscale|redraw|restore|fix|replace|repair/i, 'enhance'],
  [/video|extend|frame|motion|slower|scene/i, 'video'], [/image|new task/i, 'gallery']];
const REASONS: Record<string, Mark['icon']> = { 'Run on this card': 'pin', 'Same model': 'link', 'Model on no other card': 'download', 'Waited long': 'queued', 'Fits this card': 'chip',
  'Needs less memory': 'chip', 'Alone in the queue': 'chip', 'Someone is waiting': 'users' };
const taskMark = (task: string): Mark => ({ icon: TASKS.find(([says]) => says.test(task))?.[1] ?? 'queue', label: task });

/** Which running jobs are open: each as it was left on this device; one never touched is closed on a phone, where
 * room is short, and open elsewhere (several jobs at once on a card: closed, as they come and go every moment). */
export function useOpen(key: string, otherwise?: boolean): [boolean, () => void] {
  const kept = useUi(u => u.openRunning[key]), phone = usePhone(), open = kept ?? otherwise ?? !phone;
  return [open, () => { const u = useUi.getState(); u.set({ openRunning: { ...u.openRunning, [key]: !open } }); }];
}

/** The seconds since the list was answered, counted here once a second: a running job's time goes on between two
 *  answers (and while the server is slow to give the next). */
function useSince(at: number): number {
  const [now, setNow] = useState(at);
  useEffect(() => { setNow(Date.now()); const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, [at]);
  return at ? Math.max(0, (now - at) / 1000) : 0;
}

interface Shown { at: number /* when the list was answered (ms) */; onCancel: (id: string) => void }

function Job({ j, at, onCancel, inner, open, onToggle }: Shown & { j: QueueJob; inner?: boolean; open: boolean; onToggle: () => void }) {
  const since = useSince(at);
  const elapsed = (j.elapsed ?? 0) + since, left = j.left != null ? Math.max(0, j.left - since) : null;
  const p = j.progress, pct = p ? 100 * p.value / p.max : j.estimate && elapsed ? Math.min(99, 100 * elapsed / j.estimate) : null;
  const retry = j.tries ? RETRY[j.tries - 2] ?? `Retry ${j.tries - 1}` : null;
  const marks: Mark[] = [
    ...(j.why ? [{ icon: REASONS[j.why] ?? 'top' as const, label: j.why }] : []),
    ...(retry ? [{ icon: 'scan' as const, label: retry, warn: true }] : []),
    ...(j.overdue ? [{ icon: 'warn' as const, label: 'Much longer than usual', warn: true }] : [])];
  const name = promptOf(j) || j.task || 'Job', card = j.side ?? j.card;
  return <WorkCard data-run inner={inner} open={open} onToggle={onToggle} progress={pct} icon={taskMark(j.task || 'Job')} marks={marks}
    title={j.prompt_alias ? <AliasText alias={j.prompt_alias} /> : name}
    says={j.stopping ? <span className="warn">Stopping</span> : <>{p ? `${p.value}/${p.max}` : pct == null ? dur(elapsed) : ''}{left != null && <span className={p ? s.left : undefined}>~{dur(left)}</span>}</>}
    draggable onDragStart={e => { dragToComfy(e, jobWorkflowUrl(j.id, j.prompt_alias)); e.dataTransfer.effectAllowed = 'copy'; dragGhost(e, { label: '1 job' }); }}
    onContextMenu={e => { e.preventDefault(); e.stopPropagation(); taskMenu(j.id, e.clientX, e.clientY, false); }}>
    <div className={s.more}>
      <div className={s.facts}>
        <span>{j.stage ? `${j.stage} · ` : ''}<span title="Running for">{dur(elapsed)}</span></span>
        <span className="muted">{[j.model, lorasOf(j), j.size, settingsOf(j), j.seed != null && `seed ${j.seed}`].filter(Boolean).join(' · ')}</span>
        <span className={s.tags}>
          {card && <span data-card><Tag title={j.side ? 'Side engine' : 'Card'}>{card}</Tag></span>}
          {j.task && <Tag tone="info" title="Task">{j.task}</Tag>}
          {j.why && <Tag tone="info" title="Taken ahead of other jobs">{j.why}</Tag>}
          {retry && <Tag tone="warn" title="The engine stopped while running this job, or ran out of memory. The job is being run again.">{retry}</Tag>}
          {j.overdue && <Tag tone="warn" title="The engine or the card may be stuck">Much longer than usual</Tag>}
        </span>
      </div>
      <span className={s.does}><Panel id={j.id} /><Button size="compact-sm" tone="danger" disabled={j.stopping} title={j.stopping ? 'Stops after its current step' : undefined} onClick={() => onCancel(j.id)}>Cancel</Button></span>
    </div>
  </WorkCard>;
}

function Alone({ id, j, ...shown }: Shown & { id: string; j: QueueJob }) {
  const [open, toggle] = useOpen(id);
  return <Job j={j} open={open} onToggle={toggle} {...shown} />;
}

function Several({ id, jobs, ...shown }: Shown & { id: string; jobs: QueueJob[] }) {
  const [open, toggle] = useOpen(`${id}:several`, false), [opened, setOpened] = useState<string | null>(null);  // one of them at a time
  const names = [...new Set(jobs.map(promptOf))], card = jobs.find(j => j.card)?.card;
  return <WorkCard data-run data-card-jobs={jobs.length} progress={null} icon={taskMark(jobs[0].task || 'Job')} open={open} onToggle={toggle}
    title={names.length === 1 ? names[0] || 'Jobs' : `${names[0]} and ${names.length - 1} more`} says={`${jobs.length} jobs at once`}>
    {card && <span data-card><Tag title="Card">{card}</Tag></span>}
    {open && jobs.map(j => <Job key={j.id} j={j} inner open={opened === j.id} onToggle={() => setOpened(o => o === j.id ? null : j.id)} {...shown} />)}
  </WorkCard>;
}

/** One card's running jobs: a job alone as itself; several (its side engines') as one, with each of them inside. */
export const CardRunning = ({ id, jobs, ...shown }: Shown & { id: string; jobs: QueueJob[] }) =>
  jobs.length === 1 ? <Alone id={id} j={jobs[0]} {...shown} /> : <Several id={id} jobs={jobs} {...shown} />;
