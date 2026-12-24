// Failed jobs: every job that failed is kept with its workflow and its error, listed by how it failed. A group, or a
// job, is queued again as it was, opened as a new task (to look at it and change it first) or on the canvas, or
// dismissed. Opened from the Queue tab.
import { Fragment, useState } from 'react';
import { errorText } from '../../api/client';
import { at } from '../../lib/format';
import { session } from '../../store/session';
import { openJob } from '../canvas/actions';
import { AliasText, ask, Button, Dialog, ExpandButton, Group, Stack, Table, Text, toast, toastError } from '../../ui';
import { dismiss, idsOf, queueAgain, useFailed, useFailedList, type FailedGroup, type Which } from './api';
import s from './Failed.module.css';

type Job = ReturnType<typeof useFailedList>['data'] extends infer D ? D extends { jobs: (infer J)[] } ? J : never : never;
const PAGE = 50;
const jobs = (n: number) => `${n} job${n === 1 ? '' : 's'}`;

/** Queue again, Queue first, New task, Dismiss: for one job, a group or all. tasks: how many of the jobs New task can
 *  open (those that make an image or a video): none, and New task is not offered (an Inspect job has nothing to show there). */
function Actions({ which, n, tasks, small }: { which: Which; n: number; tasks: number; small?: boolean }) {
  const [busy, setBusy] = useState<string | null>(null);
  const size = small ? 'compact-xs' : 'compact-sm';
  const run = (name: string, fn: () => Promise<unknown>) => async () => {
    setBusy(name);
    try { await fn(); } catch (e) { toastError(errorText(e)); }
    setBusy(null);
  };
  const again = (front: boolean) => run(front ? 'first' : 'again', async () => {
    const done = await queueAgain(which, front);
    toast(`${jobs(done)} queued again${front ? ' at the top' : ''}.`);
  });
  const task = run('task', async () => {
    const ids = 'ids' in which ? which.ids : await idsOf(which, true);
    if (!ids.length) return;
    useFailed.setState({ open: false });
    session().set({ gen: ids.length > 1 ? { task: ids[0], tasks: ids } : { task: ids[0] } });
  });
  const drop = run('dismiss', async () => {
    if (n > 1 && !await ask({ title: `Dismiss ${jobs(n)}?`, message: 'The failed jobs are removed from this list. Their workflows are not kept.', action: 'Dismiss', danger: true })) return;
    await dismiss(which);
  });
  return <Group gap={6} wrap="nowrap">
    <Button size={size} loading={busy === 'again'} disabled={!!busy && busy !== 'again'} title="At the end of the queue" onClick={again(false)}>Queue again</Button>
    <Button size={size} loading={busy === 'first'} disabled={!!busy && busy !== 'first'} title="At the top of the queue" onClick={again(true)}>Queue first</Button>
    {tasks > 0 && <Button size={size} loading={busy === 'task'} disabled={!!busy && busy !== 'task'} title="Change it, then queue" onClick={task}>New task...</Button>}
    <Button size={size} tone="danger" loading={busy === 'dismiss'} disabled={!!busy && busy !== 'dismiss'} onClick={drop}>Dismiss</Button>
  </Group>;
}

function JobRow({ j }: { j: Job }) {
  const [open, setOpen] = useState(false);
  return <Fragment>
    <tr>
      <td><ExpandButton open={open} label="Error" onToggle={() => setOpen(o => !o)} /></td>
      <td>{j.task || ''}</td>
      <td className={s.prompt} title={j.positive || ''}>{j.prompt_alias ? <AliasText alias={j.prompt_alias} /> : j.positive || j.id.slice(0, 8)}</td>
      <td className="mono">{j.model || ''}</td><td className="mono">{j.size || ''}</td><td className="mono">{j.seed ?? ''}</td>
      <td className="mono">{j.finished ? at(j.finished) : ''}</td>
      <td><Group gap={6} wrap="nowrap" justify="flex-end"><Actions which={{ ids: [j.id] }} n={1} tasks={j.remake ? 1 : 0} small />
        <Button size="compact-xs" onClick={() => { useFailed.setState({ open: false }); void openJob(j.id); }}>Open in canvas</Button></Group></td>
    </tr>
    {open && <tr><td /><td colSpan={7}><pre className={s.error}>{j.error}</pre></td></tr>}
  </Fragment>;
}

function GroupJobs({ group }: { group: FailedGroup }) {
  const [limit, setLimit] = useState(PAGE);
  const { data, isFetching } = useFailedList(group.key, limit, true);
  if (!data) return <Text size="sm" c="dimmed">Reading the jobs…</Text>;
  return <>
    <Table className={s.jobs}>
      <thead><tr><th /><th>Task</th><th>Prompt</th><th>Model</th><th>Size</th><th>Seed</th><th>Failed</th><th /></tr></thead>
      <tbody>{data.jobs.map(j => <JobRow key={j.id} j={j} />)}</tbody>
    </Table>
    {data.jobs.length < group.n && <Button size="compact-xs" mt={6} loading={isFetching} onClick={() => setLimit(l => Math.min(200, l + PAGE))}
      disabled={limit >= 200}>{limit >= 200 ? `The first 200 of ${group.n} are listed` : 'Show more'}</Button>}
  </>;
}

export function FailedWindow() {
  const { open, group } = useFailed();
  const { data } = useFailedList(null, 1, open);
  const close = () => useFailed.setState({ open: false });
  return <Dialog opened={open} onClose={close} size={1100} title="Failed jobs" subtitle={data ? jobs(data.total) : undefined}>
    {!data ? <Text size="sm" c="dimmed">Reading the failed jobs…</Text> : !data.groups.length ? <Text size="sm" c="dimmed">No job has failed.</Text> : <Stack gap="sm">
      {data.groups.map(g => {
        const shown = group === g.key;
        return <div key={g.key} className={s.group} data-open={shown || undefined}>
          <div className={s.head}>
            <ExpandButton open={shown} label="Jobs" onToggle={() => useFailed.setState({ group: shown ? null : g.key })} />
            <div className={s.what}><div className={s.first}>{g.error}</div>
              <Text size="xs" c="dimmed">{jobs(g.n)}{g.last ? ` · last at ${at(g.last)}` : ''}</Text></div>
            <Actions which={{ error: g.key }} n={g.n} tasks={g.tasks ?? 0} />
          </div>
          {shown && <div className={s.body}><GroupJobs group={g} /></div>}
        </div>;
      })}
      {data.groups.length > 1 && <Group justify="flex-end" gap={8}><Text size="sm" c="dimmed">All {jobs(data.total)}</Text><Actions which={{ all: true }} n={data.total} tasks={data.groups.reduce((a, g) => a + (g.tasks ?? 0), 0)} /></Group>}
    </Stack>}
  </Dialog>;
}
