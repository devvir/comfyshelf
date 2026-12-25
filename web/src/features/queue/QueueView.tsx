// The Queue tab: ComfyUI's queue, whoever queued the jobs. Select like files, move (buttons, menu, drag),
// cancel, filter, group, remove duplicates; when each job should start; the finished ones below.
import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Group, Text } from '../../ui';
import { useDebouncedCallback } from '../../ui';
import { create } from 'zustand';
import { client, ok } from '../../api/client';
import { queryClient, refresh, refreshQueueSums, useQueue, useQueueFinished, useQueueTotals, useStatus } from '../../api/queries';
import { lastQueue, useLastQueue } from './last';
import type { QueueData, QueueJob } from '../../api/types';
import { at, dur, plural } from '../../lib/format';
import { dragToComfy, jobWorkflowUrl } from '../../lib/comfy';
import { openJob } from '../canvas/actions';
import { FailedButton } from '../failed/FailedButton';
import { JobButtons, jobEntries } from '../attributes/Edit';
import { taskMenu } from '../preview/comfy';
import { FullGraph } from '../detail/FullGraph';
import { session } from '../../store/session';
import { useUi } from '../../store/ui';
import {
  AliasText, ask, Button, EngineNotice, dragGhost, Dropdown, ExpandButton, IconButton, Pager, ProgressBar, SectionTitle, SelectionBar, showMenu, type MenuEntry, SortControl, Table, tableText, TabView, Tag, TextField, Tip, toast, toastError, ToolbarField, usePhone } from '../../ui';
import { SelectMode } from '../shell/SelectMode';
import { hopeful, type Layer } from '../../api/hopeful';
import { jobsGone, jobsMoved, queuePaused } from './hopeful';
import { sendAnyway } from './moves';
import { Held } from './Held';
import { CardStrip, runOnEntries, useCards, useCardsComing } from './Cards';
import { isRoot } from '../../app/who';
import { runEntry } from '../../app/entries';
import { onEvent } from '../../lib/events';
import s from './QueueView.module.css';

const PAGE = 100;
const SORTS = [['', 'queue'], ['prompt', 'prompt'], ['hash', 'hash'], ['model', 'model'], ['loras', 'LoRAs'], ['size', 'size'], ['steps', 'steps'], ['cfg', 'CFG'], ['sampler', 'sampler'], ['scheduler', 'scheduler'], ['seed', 'seed'], ['takes', 'time']];
const GROUPS = [['', 'none'], ['task', 'task'], ['prompt', 'prompt'], ['hash', 'hash'], ['model', 'model'], ['family', 'family'], ['loras', 'LoRAs'], ['source', 'source']];

const promptOf = (j: QueueJob) => j.prompt_alias || j.positive || '';
const lorasOf = (j: QueueJob) => (j.loras || []).map(l => l.name + (l.strength != null && l.strength !== 1 ? ` ${l.strength}` : '')).join(', ');
const settingsOf = (j: QueueJob) => [j.steps != null && `${j.steps} steps`, j.cfg != null && `cfg ${j.cfg}`, j.sampler, j.scheduler].filter(Boolean).join(' · ');
/** Empties the Finished list from now on; the jobs themselves stay (their images still name them). */
function ClearFinished() {
  const [busy, setBusy] = useState(false);
  const clear = async () => {
    setBusy(true);
    try { await ok(client.POST('/api/queue/finished/clear')); await refresh.queue(); refreshQueueSums(); } catch (e) { toastError(e); }
    setBusy(false);
  };
  return <Button size="compact-xs" loading={busy} onClick={clear}>Clear</Button>;
}

const nameOf = (d: QueueData, id: string) => [...d.running, ...d.pending, ...d.finished].find(x => x?.id === id)?.prompt_alias || id.slice(0, 8);

const RETRY = ['First retry', 'Second retry', 'Third retry'];  // a running job on another try, by how many it had

function Cells({ j, tags }: { j: QueueJob; tags?: React.ReactNode }) {
  return <>
    <td className={s.task} title={j.task || undefined}>{j.task || ''}</td>
    <td className={`${tableText.prompt} ${s.t}`} title={j.positive || ''}><span className={s.clamp}>{j.prompt_alias ? <AliasText alias={j.prompt_alias} /> : j.positive || <span className="muted">?</span>}{tags}</span></td>
    <td className="mono" title={j.prompt_hash || undefined}>{j.prompt_hash ? `#${j.prompt_hash.slice(0, 8)}` : ''}</td>
    <td className="mono">{j.model || (j.steps == null ? '' : '?')}</td><td>{lorasOf(j)}</td><td className="mono">{j.size || ''}</td><td className="mono">{j.steps ?? ''}</td><td className="mono">{j.cfg ?? ''}</td><td>{j.sampler || ''}</td><td>{j.scheduler || ''}</td><td className="mono">{j.seed ?? ''}</td>
  </>;
}

function Details({ j }: { j: QueueJob }) {
  return <div className={s.details}>
    {j.waits && <div className="warn">{j.waits}{j.anyway && <> <Button size="compact-sm" title="Do not wait for free memory" onClick={() => void sendAnyway([j.id])}>Send anyway</Button></>}</div>}
    <div>{j.positive}</div>
    <div className={`muted ${s.narrow}`}>{[j.model, lorasOf(j), j.size, settingsOf(j), j.seed != null && `seed ${j.seed}`, j.prompt_hash && `#${j.prompt_hash.slice(0, 8)}`,
      j.estimate != null && `takes ${dur(j.estimate)}`].filter(Boolean).join(' · ')}</div>
    <div className="muted">{[j.family_label, j.denoise != null && j.denoise !== 1 && `denoise ${j.denoise}`, j.guidance != null && `guidance ${j.guidance}`,
      j.shift != null && `shift ${j.shift}`, j.source, j.id].filter(Boolean).join(' · ')}</div>
    <Group gap={6} mt={4}>{j.sampler && <Button size="compact-sm" onClick={() => session().set({ gen: { task: j.id } })}>New task...</Button>}
      <JobButtons id={j.id} />
      <Button size="compact-sm" onClick={() => openJob(j.id)}>Open in canvas</Button></Group>
    <FullGraph job={j.id} />
  </div>;
}

/** A job's side panel (its settings, its picture while it is generated), from its row. */
const Panel = ({ id }: { id: string }) => <IconButton icon="details" label="Side panel" size={26} iconSize={16}
  onClick={e => { e.stopPropagation(); session().set({ detail: { kind: 'task', id } }); }} onDoubleClick={e => e.stopPropagation()} />;

/** The seconds since the list was answered, counted here once a second: a running job's time goes on between two
 *  answers (and while the server is slow to give the next). */
function useSince(at: number): number {
  const [now, setNow] = useState(at);
  useEffect(() => { setNow(Date.now()); const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, [at]);
  return at ? Math.max(0, (now - at) / 1000) : 0;
}

function Running({ j, inner }: { j: QueueJob; inner?: boolean /* one of a card's several: a line, no bar */ }) {
  const since = useSince(qState.at);
  const elapsed = (j.elapsed ?? 0) + since, left = j.left != null ? Math.max(0, j.left - since) : null;
  const p = j.progress, pct = p ? 100 * p.value / p.max : j.estimate && elapsed ? Math.min(99, 100 * elapsed / j.estimate) : 0;
  return <div className={inner ? s.runInner : s.run} data-run draggable onDragStart={e => { dragToComfy(e, jobWorkflowUrl(j.id, j.prompt_alias)); e.dataTransfer.effectAllowed = 'copy'; dragGhost(e, { label: '1 job' }); }}
    onContextMenu={e => { e.preventDefault(); taskMenu(j.id, e.clientX, e.clientY, false); }}>
    <div className={s.runRow}>
      {!inner && <b className={j.stopping ? 'warn' : 'acc'}>{j.stopping ? 'Stopping' : 'Running'}</b>}{j.side ? <Tag title="Side engine">{j.side}</Tag> : j.card && <span data-card><Tag title="Card">{j.card}</Tag></span>}{j.task && <Tag tone="info" title="Task">{j.task}</Tag>}{j.why && <Tag tone="info" title="Taken ahead of other jobs">{j.why}</Tag>}{j.tries && <Tag tone="warn" title="The engine stopped while running this job, or ran out of memory. The job is being run again.">{RETRY[j.tries - 2] ?? `Retry ${j.tries - 1}`}</Tag>}{j.overdue && <Tag tone="warn" title="The engine or the card may be stuck">Much longer than usual</Tag>}<span className={`${s.ellipsis} ${s.runName}`}>{promptOf(j)}</span>
      <span className={`muted ${s.ellipsis} ${s.runWhat}`}>{[j.model, lorasOf(j), j.size, settingsOf(j), j.seed != null && `seed ${j.seed}`].filter(Boolean).join(' · ')}</span>
      <span className={`mono ${s.runTime}`}>{j.stage ? `${j.stage} · ` : ''}{p ? `step ${p.value}/${p.max} · ` : ''}<span title="Running for">{dur(elapsed)}</span>{left != null ? ` · ~${dur(left)} left` : ''}</span>
      <span className={s.runStop}><Panel id={j.id} /><Button size="compact-sm" tone="danger" disabled={j.stopping} title={j.stopping ? 'Stops after its current step' : undefined} onClick={() => cancel([j.id])}>Cancel</Button></span>
    </div>
    {!inner && <ProgressBar value={pct} mt={8} />}
  </div>;
}

const HOLD_BAR_MS = 5000;  // a card's bar stays this long after its last job, so the gap before its next one shows nothing

/** One card's running jobs as one bar: a job alone as itself; several (its side engines') as how many, and what,
 * with each of them listed when opened. */
function CardRunning({ jobs, open, onToggle }: { jobs: QueueJob[]; open: boolean; onToggle: () => void }) {
  if (jobs.length === 1) return <Running j={jobs[0]} />;
  const names = [...new Set(jobs.map(promptOf))];
  const card = jobs.find(j => j.card)?.card;
  return <div className={s.run} data-run data-card-jobs={jobs.length}>
    <div className={s.runRow}>
      <b className="acc">Running</b>{card && <span data-card><Tag title="Card">{card}</Tag></span>}
      <span className={`${s.ellipsis} ${s.runName}`}>{names.length === 1 ? names[0] : `${names[0]} and ${names.length - 1} more`}</span>
      <span className={`muted ${s.runWhat}`}>{jobs.length} jobs at once</span>
      <span className={s.runStop}><ExpandButton open={open} onToggle={onToggle} label={open ? 'Hide jobs' : 'Show jobs'} /></span>
    </div>
    <ProgressBar value={100} striped animated mt={8} />
    {open && <div className={s.runList}>{jobs.map(j => <Running key={j.id} j={j} inner />)}</div>}
  </div>;
}

// Play/pause (pausing lets the running job finish) and stop (pauses now; the running job goes back to the top).
function Playback({ d }: { d: QueueData }) {
  // shown at once: the button is the other one before the server has answered (refused, it is back, with the reason)
  const run = (layers: Layer[], f: () => Promise<unknown>) => act(layers, f);
  return <Group gap={2} wrap="nowrap">
    <IconButton icon={d.paused ? 'play' : 'pause'} label={d.paused ? 'Resume' : 'Pause'} tip={d.paused ? 'Resume' : 'Pause after this job'}
      onClick={() => run(queuePaused(!d.paused), () => ok(client.PUT('/api/queue/paused', { body: { paused: !d.paused } })))} />
    <IconButton icon="stop" label="Stop" tip="Stop now" disabled={!d.running.length}
      onClick={() => run(queuePaused(true), () => ok(client.POST('/api/queue/stop')))} />
  </Group>;
}

/** What can be done with the jobs selected: their menu's entries. One with an id is a command too (commands.ts). */
function actionsFor(j: QueueJob): MenuEntry[] {
  const n = useSel.getState().sel.size;
  return [
    ...(runsQueue() ? [{ id: 'queue.top', label: 'Move to top', run: () => moveSelected('top') }, { id: 'queue.bottom', label: 'Move to bottom', run: () => moveSelected('bottom') }, ...runOnEntries(selected()), '-' as const] : []),
    ...(j.anyway ? [{ id: 'queue.anyway', label: 'Send anyway', title: 'Do not wait for free memory', run: () => void sendAnyway(selected()) }] : []),
    // one entry, for what is selected (as in the gallery): the job alone, or every job picked
    // (a job that makes nothing, an Inspect job, has nothing New task could show)
    ...(!j.sampler ? [] : n > 1 ? [{ id: 'queue.new_task', label: `New task for ${n} jobs...`, run: () => session().set({ gen: { task: j.id, tasks: selected() } }) }]
      : [{ id: 'queue.new_task', label: 'New task...', run: () => session().set({ gen: { task: j.id } }) }]),
    ...jobEntries(selected()),
    { id: 'queue.canvas', label: 'Open in canvas', run: () => openJob(j.id) },
    { id: 'queue.cancel', label: `Cancel ${n > 1 ? `${n} jobs` : 'this job'}`, danger: true, run: () => cancel(selected()) }];
}

/** root runs the queue (its order, pausing, stopping); a user adds, sees and removes their own jobs. */
const runsQueue = isRoot;

// ---------------------------------------------------------------- state outside React: the menus and keys use it too
const qState = { data: null as QueueData | null, at: 0 /* when the list was answered (ms) */ };
interface Sel { sel: Set<string>; anchor: string | null; focus: string | null; open: Set<string> }
const useSel = create<Sel>(() => ({ sel: new Set(), anchor: null, focus: null, open: new Set() }));

/** The page's jobs, in the order listed. The list sends one page; the ids of every page are asked for when needed
 *  (listed: Select all, a group, a Shift range reaching another page). */
const order = () => (qState.data?.pending ?? []).map(j => j.id);
/** The selected jobs that are still waiting, as far as the page knows: a job that started or ended since it was picked is left out. */
const waitingSel = () => { const sel = useSel.getState().sel, d = qState.data, gone = new Set([...(d?.running ?? []), ...(d?.finished ?? [])].map(j => j?.id));
  return { sel, left: [...sel].filter(i => !gone.has(i)) }; };
/** The selection, as listed when the page holds it all; else in the order it was picked (a range or Select all: as listed). */
const selected = () => { const { sel, left } = waitingSel(), page = order(); return left.every(i => page.includes(i)) ? page.filter(i => sel.has(i)) : [...sel]; };
/** The selection in the order listed, every page included, for a move: the block keeps the order the user sees. */
async function inListOrder(): Promise<string[]> {
  const { sel, left } = waitingSel(), page = order();
  if (left.every(i => page.includes(i))) return page.filter(i => sel.has(i));
  return (await listed()).filter(i => sel.has(i));
}
/** The ids of every job listed (every page), in the order listed; key: one group's. */
async function listed(key = ''): Promise<string[]> {
  const u = useUi.getState();
  return (await ok(client.GET('/api/queue/ids', { params: { query: { q: u.qq, group: u.qgroup, sort: u.qsort, desc: u.qdesc, key } } }))).ids;
}
async function selectAll(add = false, key = '') {
  // the page's own rows at once; the other pages' when the server has listed them
  if (!key) { const sel = add ? new Set(useSel.getState().sel) : new Set<string>(); order().forEach(i => sel.add(i)); useSel.setState({ sel }); }
  try { const ids = await listed(key); const sel = add ? new Set(useSel.getState().sel) : new Set<string>(); ids.forEach(i => sel.add(i)); useSel.setState({ sel }); }
  catch (e) { toastError(e); }
}
// a job that started or ended is no longer waiting: no longer selected
// (taken out together: thousands of jobs cancelled at once each say so, and the selection is copied once for them all)
const left: string[] = [];
onEvent(['job.started', 'job.ended'], e => {
  if (!useSel.getState().sel.has(e.data.id as string)) return;
  if (!left.length) setTimeout(() => { const sel = new Set(useSel.getState().sel); for (const id of left.splice(0)) sel.delete(id); useSel.setState({ sel }); });
  left.push(e.data.id as string);
});

// The queue's actions are shown at once and then made (api/hopeful.ts): refused, the list is put back and the
// reason is said. The list is read again afterwards either way.
async function act<T>(layers: Layer[], fn: () => Promise<T>, done?: (r: T) => string | null) {
  try { const r = await hopeful(layers, fn); const said = done?.(r); if (said) toast(said); } catch (e) { toastError(e); }
  finally { refresh.queue(); refreshQueueSums(); }
}
/** The list is in the queue's own order (not sorted, searched or grouped): a move shows where the job goes. */
const inQueueOrder = () => { const u = useUi.getState(); return !u.qsort && !u.qq && !u.qgroup; };
function move(ids: string[], to: string, ref?: string) {
  if (!runsQueue()) return;
  if (!ids.length) return;
  // said only when it did not go as shown: the list itself is the answer
  return act(jobsMoved(ids, to, ref, inQueueOrder()), () => ok(client.POST('/api/queue/move', { body: { ids, to, ref } })),
    r => r.skipped ? `${plural(r.moved, 'job')} moved. ${r.skipped} had already started.` : inQueueOrder() ? null : `${plural(r.moved, 'job')} moved.`);
}
/** The selection moved as one block, in the order listed. */
const moveSelected = (to: string, ref?: string) => inListOrder().then(ids => move(ids, to, ref), toastError);
async function cancel(ids: string[]) {
  const n = `${plural(ids.length, 'job')}`;
  if (!ids.length || !await ask({ title: `Cancel ${n}?`, message: ids.length === 1 ? 'The job will be removed from the queue.' : `The ${ids.length} jobs will be removed from the queue.`, action: `Cancel ${n}`, danger: true, cancel: 'Keep' })) return;
  const sel = new Set(useSel.getState().sel); ids.forEach(i => sel.delete(i)); useSel.setState({ sel });
  return act(jobsGone(ids), () => ok(client.POST('/api/queue/cancel', { body: { ids } })), r => `${plural(r.cancelled, 'job')} cancelled.`);
}
async function removeDups(d: QueueData) {
  const made = d.dups - d.repeats;
  const why = [d.repeats && `${d.repeats} job${d.repeats === 1 ? ' repeats' : 's repeat'} a job ahead in the queue`, made && `${made} job${made === 1 ? ' already has its' : 's already have their'} result in the gallery`].filter(Boolean).join('. ');
  const n = `${plural(d.dups, 'duplicate job')}`;
  if (!await ask({ title: `Remove ${n}?`, message: why.charAt(0).toUpperCase() + why.slice(1) + '.', action: 'Remove', danger: true })) return;
  act([], () => ok(client.POST('/api/queue/cancel_duplicates')), r => `${plural(r.cancelled, 'duplicate job')} removed.`);
}
let clicks: [string | null, string | null] = [null, null];  // the rows of the last two clicks: a double click is two on one row
/** A double click on a job, not two quick clicks (or taps) on neighbours, nor two taps that pick in Select mode. */
const twice = (id: string) => !session().selecting && clicks[0] === id && clicks[1] === id;
function pick(id: string, e: { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean }) {
  clicks = [clicks[1], id];
  if (session().selecting) e = { ctrlKey: true, shiftKey: false, metaKey: false };  // Select mode (a phone): a tap picks, like Ctrl+click
  const all = order(), st = useSel.getState();
  const range = (all: string[]) => {  // from the anchor to this job, as listed
    const a = all.indexOf(st.anchor!), b = all.indexOf(id), sel = e.ctrlKey || e.metaKey ? new Set(st.sel) : new Set<string>();
    if (a < 0 || b < 0) return;
    all.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(i => sel.add(i));
    useSel.setState({ sel, focus: id });
  };
  if (e.shiftKey && st.anchor && all.includes(st.anchor)) range(all);
  else if (e.shiftKey && st.anchor) { useSel.setState({ focus: id }); listed().then(range, toastError); }  // the anchor is on another page
  else if (e.ctrlKey || e.metaKey) { const sel = new Set(st.sel); if (sel.has(id)) sel.delete(id); else sel.add(id); useSel.setState({ sel, anchor: id, focus: id }); }
  else useSel.setState({ sel: new Set([id]), anchor: id, focus: id });
}

export function QueueView() {
  const u = useUi(), st = useSel(), phone = usePhone();
  const [offset, setOffset] = useState(0);
  const [dragging, setDragging] = useState(false);
  const params = useMemo(() => ({ q: u.qq, group: u.qgroup, offset, limit: PAGE, sort: u.qsort, desc: u.qdesc }), [u.qq, u.qgroup, offset, u.qsort, u.qdesc]);
  const { data: read, error, dataUpdatedAt } = useQueue(params, !dragging);
  // until the list is read (the tab just opened, the server just restarted): the list as last shown, at once
  const space = (queryClient.getQueryData(['access']) as { profile?: { id?: number } } | undefined)?.profile?.id ?? null;
  const first = offset === 0 && !u.qq && !u.qgroup && !u.qsort;
  const kept = useMemo(() => (!read && first ? lastQueue(space) : null), [read, first, space]);
  const old = !read && !!kept;
  // (its running jobs only while they can still be the ones running)
  const sums = useQueueTotals().data, done = useQueueFinished().data;
  const shownPage = useMemo(() => read ?? (kept ? { ...kept.data, running: Date.now() - kept.at < 60_000 ? kept.data.running : [] } : undefined), [read, kept]);  // eslint-disable-line react/purity -- how old what was kept is
  // the page, with the whole queue's sums and the finished jobs once they are read (until then: none said)
  const d = useMemo(() => shownPage && { ...shownPage, ...(sums ? { dups: sums.dups, repeats: sums.repeats, done_at: sums.done_at, unknown: sums.unknown, now: sums.now } : {}),
    finished: done?.finished ?? shownPage.finished }, [shownPage, sums, done]);
  qState.at = read ? dataUpdatedAt : kept?.at ?? 0;
  const keptAt = useRef(0);
  useEffect(() => {  // kept for the next opening: now and then, not at every answer
    if (!read || !first || read.offset !== 0 || Date.now() - keptAt.current < 10_000) return;
    keptAt.current = Date.now();
    useLastQueue.getState().keep(read, space);
  }, [read, first, space]);
  const { data: engine } = useStatus();
  // the running jobs are the list's own, as last answered (it is read again when a job starts or ends). They were
  // shown only while the status named the same jobs: two reads, which with jobs of a second each seldom agreed, and
  // a card making an image a second showed nothing, or "No job is running"
  const going = !!d && !d.paused && !d.held && d.total > 0;
  const running = d?.running ?? [];
  // one bar per card, in the cards' order: a card keeps its bar while the queue goes on, between two of its jobs too,
  // so bars neither come nor go as the jobs on its side engines start and end
  const byCard = useRef(new Map<string, { jobs: QueueJob[]; seen: number }>());
  const fresh = new Map<string, QueueJob[]>(), clock = performance.now();  // eslint-disable-line react/purity -- when each card was last seen running: the render's own time
  for (const j of running) { const k = j.card_id ?? j.card ?? ''; fresh.set(k, [...(fresh.get(k) ?? []), j]); }  // by the card itself: its name can change (not answering)
  for (const [k, v] of byCard.current) if (!going || (!fresh.has(k) && clock - v.seen > HOLD_BAR_MS)) byCard.current.delete(k);
  for (const [k, jobs] of fresh) byCard.current.set(k, { jobs, seen: clock });
  const bars = [...byCard.current].map(([k, v]) => [k, v.jobs] as const).sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }));
  const [openCards, setOpenCards] = useState<Set<string>>(new Set());
  // the room the running jobs take is kept while the pointer is over the Queue: a job that ends does not pull the
  // list up under it. With the pointer elsewhere nothing can be clicked by mistake, and the room is given back (kept
  // for good, a card that had shown its many jobs left the list far below an empty space)
  const runBox = useRef<HTMLDivElement>(null), [runRoom, setRunRoom] = useState(0), over = useRef(false);
  useLayoutEffect(() => {
    if (!over.current) { if (runRoom) setRunRoom(0); return; }
    const h = runBox.current?.scrollHeight ?? 0;
    if (running.length && h > runRoom) setRunRoom(h);
  }, [d, running.length, runRoom, openCards]);
  const cards = useCards(runsQueue()), cardsComing = useCardsComing(runsQueue());
  qState.data = d || null;  // what the keys, the menus and this very render's selection bar act on: the list as shown
  useEffect(() => () => { qState.data = null; }, []);
  const [q, setQ] = useState(u.qq);
  const applyQ = useDebouncedCallback((v: string) => { u.set({ qq: v }); setOffset(0); }, 250);
  const [drop, setDrop] = useState<{ id: string; to: 'before' | 'after' } | null>(null);
  // A drag is over when its row says so (onDragEnd), and also when the row cannot: a row that left the list mid-drag
  // (its job started) sends no end, and some systems send none at all. The list is not read while a drag lasts, so
  // a drag that never ended left it as it was for good: jobs cancelled stayed listed. The window sees every drag
  // end, and the mouse moving with no button held means none is going on (a drag sends no mouse events).
  useEffect(() => {
    if (!dragging) return;
    const over = () => { setDragging(false); setDrop(null); };
    const moved = (e: MouseEvent) => { if (!e.buttons) over(); };
    window.addEventListener('dragend', over); window.addEventListener('drop', over); window.addEventListener('mousemove', moved);
    return () => { window.removeEventListener('dragend', over); window.removeEventListener('drop', over); window.removeEventListener('mousemove', moved); };
  }, [dragging]);
  const table = useRef<HTMLDivElement>(null);
  const want = useRef<{ offset: number; last: boolean; extend: boolean } | null>(null);  // a job reached with the arrows on another page

  // the page the server answered with (the list got shorter); a job reached with the arrows on the next page: selected
  useEffect(() => {
    if (!d) return;
    if (d.offset !== offset) setOffset(d.offset);
    const w = want.current, ids = d.pending.map(j => j.id);
    if (w && d.offset === w.offset && ids.length) {
      want.current = null;
      const id = w.last ? ids[ids.length - 1] : ids[0], x = useSel.getState();
      useSel.setState(w.extend ? { focus: id, sel: new Set([...x.sel, id]) } : { focus: id, sel: new Set([id]), anchor: id });
      requestAnimationFrame(() => table.current?.querySelector(`[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: 'nearest' }));
    }
  }, [d]);  // eslint-disable-line react-hooks/exhaustive-deps
  // searched or grouped otherwise: what was selected may not be listed
  useEffect(() => { useSel.setState({ sel: new Set() }); }, [u.qq, u.qgroup]);

  // the arrows' walk through the list, another page included: the commands' (commands.ts)
  useEffect(() => {
    const walk = (by: number, extend: boolean) => {
      const all = order(), x = useSel.getState(), sel = selected();
      const from = all.indexOf(x.focus!) < 0 ? all.indexOf(sel[by < 0 ? 0 : sel.length - 1]) : all.indexOf(x.focus!);
      const total = qState.data?.shown ?? 0;
      if (from >= 0 && (from + by < 0 || from + by >= all.length) && offset + from + by >= 0 && offset + from + by < total) {
        want.current = { offset: offset + (by < 0 ? -PAGE : PAGE), last: by < 0, extend };  // the next page's first job (or the previous page's last)
        setOffset(want.current.offset);
        return;
      }
      const i = Math.min(all.length - 1, Math.max(0, from + by)), id = all[i];
      if (id === undefined || (i === from && x.sel.size === 1)) return;
      if (extend && x.anchor && all.includes(x.anchor)) { const a = all.indexOf(x.anchor); useSel.setState({ focus: id, sel: new Set(all.slice(Math.min(a, i), Math.max(a, i) + 1)) }); }
      else useSel.setState({ focus: id, sel: new Set([id]), anchor: id });
      requestAnimationFrame(() => table.current?.querySelector(`[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: 'nearest' }));
    };
    walkTo = walk;
    return () => { if (walkTo === walk) walkTo = null; };
  }, [offset]);

  // nothing to show yet (the first time here): the tab as it will be, the cards as they are, and a line that says it is being read
  if (!d) return <TabView tools={error ? <EngineNotice conn={{ ok: false, error: String((error as Error).message), starting: !!engine?.starting }} /> : <Text size="sm" c="dimmed">Reading the queue…</Text>}>
    <CardStrip cards={cards} coming={cardsComing} />{!error && <ProgressBar value={100} animated aria-label="Reading the queue" mt={8} />}</TabView>;

  const pages = Math.ceil(d.shown / d.limit), page = Math.floor(d.offset / d.limit);
  const sortBy = (k: string) => {  // asc, desc, back to the queue's order
    if (!k || u.qsort !== k) u.set({ qsort: k, qdesc: false }); else if (!u.qdesc) u.set({ qdesc: true }); else u.set({ qsort: '', qdesc: false });
    setOffset(0);
  };
  const th = (k: string, label: string) => <th className={s.sortable} data-on={u.qsort === k || undefined} title="Sort the list" onClick={() => sortBy(k)}>
    {label}{u.qsort === k ? (u.qdesc ? ' ▾' : ' ▴') : ''}</th>;
  const dropAt = (e: React.DragEvent) => {
    const tr = (e.target as Element).closest<HTMLElement>('tr[data-job]');
    if (!tr || st.sel.has(tr.dataset.id!)) return null;
    const r = tr.getBoundingClientRect();
    return { id: tr.dataset.id!, to: e.clientY < r.top + r.height / 2 ? 'before' as const : 'after' as const };
  };
  const menu = (j: QueueJob, x: number, y: number) => {
    if (!st.sel.has(j.id)) useSel.setState({ sel: new Set([j.id]), anchor: j.id, focus: j.id });
    showMenu(x, y, actionsFor(j));
  };

  let last: string | null = null;
  return (
    <TabView tools={<>
        {runsQueue() && <Playback d={d} />}
        {old && <Tip label="As last shown. Reading it again"><span className="muted" data-old>Updating…</span></Tip>}
        <Text size="sm" c="dimmed"><b className={s.ink}>{d.total}</b> waiting{d.held ? <Held why={d.held} /> : d.paused ? <> · <span className="warn">paused</span></>
          : d.done_at ? <> · done ~{at(d.done_at)} <span className="muted">({dur(d.done_at - d.now)})</span></> : ''}
          {d.unknown > 0 && <Tip label="No timing data yet"><span> · {d.unknown} not estimated</span></Tip>}
          {!!d.short?.length && <Tip label="Prompts need 3 letters"><span className="warn" data-short> · Prompts not searched: {d.short.join(', ')}</span></Tip>}
</Text>
        {d.dups > 0 && <Button size="compact-sm" tone="danger" title="Remove duplicate jobs"
          onClick={() => removeDups(d)}>Remove {plural(d.dups, 'duplicate')}</Button>}
        <FailedButton />
        {phone && <SelectMode hint="A tap picks a job" onLeave={() => useSel.setState({ sel: new Set() })} />}
        <span style={{ flex: 1 }} />
        {/* always there: how many rows match is read here, with one page too (its arrows then have nowhere to go) */}
        <Pager size={28} label={<span data-count>{d.shown ? <>{d.offset + 1}–{Math.min(d.shown, d.offset + d.limit)} of {d.shown}</> : '0 of 0'}</span>} canPrev={!!page} canNext={page < pages - 1}
          onPrev={() => setOffset(Math.max(0, offset - PAGE))} onNext={() => setOffset(offset + PAGE)} />
        <TextField w={phone ? '100%' : 200} type="search" data-find="queue" placeholder="Filter: text, seed or #hash" value={q} onChange={v => { setQ(v); applyQ(v); }} />
        <ToolbarField label="Order" title="List order">
          <SortControl width={phone ? 88 : 100} value={u.qsort} options={SORTS.map(([value, label]) => ({ value, label }))} desc={u.qdesc} directionless={!u.qsort}
            onChange={v => { u.set({ qsort: v, qdesc: false }); setOffset(0); }} onDirection={d => { u.set({ qdesc: d }); setOffset(0); }} /></ToolbarField>
        <ToolbarField label="Group by">
          <Dropdown size="xs" w={phone ? 88 : 100} value={u.qgroup} data={GROUPS.map(([value, label]) => ({ value, label }))} onChange={v => { u.set({ qgroup: v }); setOffset(0); }} /></ToolbarField>
      </>}>
      <div ref={table} onMouseEnter={() => { over.current = true; }} onMouseLeave={() => { over.current = false; setRunRoom(0); }}>
        <CardStrip cards={cards} coming={cardsComing} />
        <div ref={runBox} style={{ minHeight: runRoom || undefined, display: 'flow-root' }}>{/* flow-root: the last job's margin is inside the room kept */}
          {bars.length ? bars.map(([k, js]) => <CardRunning key={k} jobs={js} open={openCards.has(k)}
            onToggle={() => { setRunRoom(0); setOpenCards(o => { const n = new Set(o); if (n.has(k)) n.delete(k); else n.add(k); return n; }); }} />)
            : <p className="muted">No job is running.</p>}
        </div>
        {d.pending.length ? <Table className={`${s.list} ${s.wait}`} data-sorted={u.qsort || undefined}
          onDragOver={e => { if (!dragging || !runsQueue()) return; const a = dropAt(e); setDrop(a); if (a) e.preventDefault(); }}
          onDrop={e => { const a = dragging && dropAt(e); setDrop(null); if (!a) return; e.preventDefault(); setDragging(false); moveSelected(a.to, a.id); }}>
          <thead><tr><th /><th className={s.pos} title="Place in the queue">#</th>{th('task', 'Task')}{th('prompt', 'Prompt')}{th('hash', 'Hash')}{th('model', 'Model')}{th('loras', 'LoRAs')}{th('size', 'Size')}{th('steps', 'Steps')}{th('cfg', 'CFG')}{th('sampler', 'Sampler')}{th('scheduler', 'Scheduler')}
            {th('seed', 'Seed')}{th('takes', 'Takes')}<th className={s.sortable} data-on={!u.qsort || undefined} title="Queue order" onClick={() => sortBy('')}>Starts</th><th /></tr></thead>
          <tbody>{d.pending.map(j => {
            const head = u.qgroup && j.group !== last ? d.groups.find(x => x.key === j.group) : null;
            last = j.group || null;
            const open = st.open.has(j.id);
            return <Fragment key={j.id}>
              {head && <tr className={s.group} onClick={e => {  // a group header selects its jobs, on every page (Ctrl: adds them)
                void selectAll(e.ctrlKey || e.metaKey, head.key);
              }}><td colSpan={phone ? 5 : 15}><b>{head.key}</b> <small className="muted">{plural(head.count, 'job')}{head.seconds != null ? ` · ${dur(head.seconds)}` : ''}</small></td></tr>}
              <tr data-job data-id={j.id} className={s.job} aria-selected={st.sel.has(j.id)} data-sel={st.sel.has(j.id) || undefined} data-moving={(dragging && st.sel.has(j.id)) || undefined}
                data-drop={drop?.id === j.id ? drop.to : undefined} draggable={!phone}
                onClick={e => pick(j.id, e)} onDoubleClick={() => { if (twice(j.id)) session().set({ gen: { task: j.id } }); }}
                onContextMenu={e => { e.preventDefault(); menu(j, e.clientX, e.clientY); }}
                onMouseDown={e => { if (e.shiftKey) e.preventDefault(); }}
                onDragStart={e => {  // the selection if the row is in it, else that row: moved here, or its workflow opened in ComfyUI
                  if (!st.sel.has(j.id)) useSel.setState({ sel: new Set([j.id]), anchor: j.id, focus: j.id });
                  setDragging(true);
                  e.dataTransfer.effectAllowed = 'copyMove';
                  e.dataTransfer.setData('text/plain', j.id);
                  dragToComfy(e, jobWorkflowUrl(j.id, nameOf(d, j.id)));
                  const n = useSel.getState().sel.size;
                  dragGhost(e, { label: `${plural(n, 'job')}` });
                }}
                onDragEnd={() => { setDragging(false); setDrop(null); }}>
                <td><ExpandButton open={open} label="Details" onToggle={() => { const o = new Set(st.open); if (open) o.delete(j.id); else o.add(j.id); useSel.setState({ open: o }); }} /></td>
                <td className={`mono ${s.pos}`}>{j.pos}</td>
                <Cells j={j} tags={<>{j.dup_of && <Tag title="Duplicate of an earlier job">repeat</Tag>}{j.made && <Tag title="Already in the gallery">generated</Tag>}{j.card && <Tag title="Runs on this card">{j.card}</Tag>}{j.waits && <Tag tone="warn" title={j.waits}>Waiting</Tag>}</>} />
                <td className="mono">{dur(j.estimate)}</td><td className="mono">{d.paused || d.held || !runsQueue() ? '' : j.starts ? at(j.starts) : '?'}</td>
                <td className={s.side}><Panel id={j.id} /></td>
              </tr>
              {open && <tr className={s.det}><td /><td /><td colSpan={phone ? 3 : 14}><Details j={j} /></td></tr>}
            </Fragment>;
          })}</tbody>
        </Table> : <p className="muted">{d.total ? 'No jobs match the filter.' : 'The queue is empty.'}</p>}
        {d.shown < d.total && d.pending.length > 0 && <p className="muted">{d.total - d.shown} hidden by the filter</p>}

        {d.finished.length > 0 && <>
          <SectionTitle apart extra={<ClearFinished />}>Finished</SectionTitle>
          <Table className={`${s.list} ${s.done}`}>
            <thead><tr><th /><th>Task</th><th>Prompt</th><th>Hash</th><th>Model</th><th>LoRAs</th><th>Size</th><th>Steps</th><th>CFG</th><th>Sampler</th><th>Scheduler</th><th>Seed</th><th>Took</th><th>At</th><th /></tr></thead>
            <tbody>{d.finished.slice(0, 40).map(j => <Fragment key={j.id}>
              <tr draggable onDragStart={e => { dragToComfy(e, jobWorkflowUrl(j.id, nameOf(d, j.id))); e.dataTransfer.effectAllowed = 'copy'; dragGhost(e, { label: '1 job' }); }}
                onDoubleClick={() => session().set({ gen: { task: j.id } })}>
                <td>{j.status === 'done' ? <span className="ok">✓</span> : <span className="warn">✗</span>}</td>
                <Cells j={j} /><td className="mono">{dur(j.seconds)}</td><td className="mono">{j.finished ? at(j.finished) : ''}</td>
                <td className={s.side}><Panel id={j.id} /></td>
              </tr>
              {j.error && j.error !== 'cancelled' && <tr className={s.det}><td /><td colSpan={phone ? 3 : 14} className="warn">{j.error.split('\n')[0]}</td></tr>}
            </Fragment>)}</tbody>
          </Table>
        </>}
      </div>
      {st.sel.size > 0 && <SelectionBar count={st.sel.size} actions={[
        ...(runsQueue() ? [{ label: 'Top', title: 'Run first', run: () => moveSelected('top') }, { label: 'Up', run: () => moveSelected('up') },
          { label: 'Down', run: () => moveSelected('down') }, { label: 'Bottom', title: 'Run last', run: () => moveSelected('bottom') }] : []),
        { label: 'New task...', run: () => session().set({ gen: st.sel.size > 1 ? { task: selected()[0], tasks: selected() } : { task: selected()[0] } }) },
        ...jobEntries(selected()), { label: 'Cancel', danger: true, run: () => cancel(selected()) },
        ...(st.sel.size < d.shown ? [{ label: 'Select all', run: () => void selectAll() }] : []),
        { label: 'Clear selection', run: () => useSel.setState({ sel: new Set() }) }]} />}
    </TabView>
  );
}

// ---------------------------------------------------------------- by keys (commands.ts)
let walkTo: ((by: number, extend: boolean) => void) | null = null;  // set while the list is on the page
/** The selected job the keys act on: the one in focus, else the first. */
const chosen = () => { const x = useSel.getState(), id = x.focus && x.sel.has(x.focus) ? x.focus : selected()[0]; return qState.data?.pending.find(j => j.id === id); };
const some = () => useSel.getState().sel.size > 0;
export const queueKeys = {
  walk: (by: number, extend: boolean) => some() && walkTo ? walkTo(by, extend) : false,
  move: (to: 'top' | 'up' | 'down' | 'bottom') => some() && runsQueue() ? void moveSelected(to) : false,
  selectAll: () => void selectAll(),
  clear: () => { useSel.setState({ sel: new Set() }); },
  some,
  details: () => { const j = chosen(); return j ? session().set({ detail: { kind: 'task', id: j.id } }) : false; },
  /** An action of the jobs' menu. */
  act: (id: string) => {
    const j = chosen();
    if (!j) return false;
    const r = document.querySelector(`[data-id="${CSS.escape(j.id)}"]`)?.getBoundingClientRect();
    void runEntry(actionsFor(j), id, () => r ? { x: r.left + 120, y: r.bottom } : { x: innerWidth / 3, y: innerHeight / 3 });
  },
  pause: () => { const d = qState.data; return d && runsQueue() ? void act(queuePaused(!d.paused), () => ok(client.PUT('/api/queue/paused', { body: { paused: !d.paused } }))) : false; },
};
