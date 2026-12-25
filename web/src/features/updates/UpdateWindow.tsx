// The Update window (the avatar's menu, Update): what is newer than what runs, and updating to it. ComfyShelf itself
// on top (fetched, built and started again by ./shelf update); the engine under it (ComfyUI and its node packs, each
// ticked or not: the engine is rebuilt with exactly the versions listed). What the builder does shows at the bottom.
import { useState } from 'react';
import { useBuild } from '../../api/queries';
import { plural } from '../../lib/format';
import { useSession } from '../../store/session';
import { Button, Check, Dialog, Hint, Link, Notice, ProgressBar, SectionTitle, Table, TextBlock, ask, toastError } from '../../ui';
import { failedText, task } from '../manager/BuildLog';
import { lookAgain, updateEngine, updateShelf, useUpdates, type Updates } from './updates';
import s from './UpdateWindow.module.css';

const day = (d?: string | null) => d ? new Date(`${d}T12:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '';
/** What changed between two commits, on GitHub; the repository itself elsewhere. */
const changesOf = (url: string, from: string, to: string) => url.includes('github.com') ? `${url.replace(/\.git$/, '')}/compare/${from}...${to}` : url;
let started: string | null = null;  // the version this page updated ComfyShelf from: another one since, and the page is the old one's

function Shelf({ u, busy }: { u: Updates['shelf']; busy: boolean }) {
  const go = async () => {
    if (!await ask({ title: 'Update ComfyShelf?', action: 'Update',
      message: 'ComfyShelf downloads the new version, builds it and restarts. This can take several minutes, and the page is offline for a moment. Any running job will be cancelled. Waiting jobs stay in the queue.' })) return;
    started = u.at ?? null;
    await updateShelf().catch(toastError);
  };
  return <>
    <SectionTitle extra={<Button size="xs" tone="primary" disabled={busy || !u.behind} onClick={() => void go()}>Update ComfyShelf</Button>} apart>ComfyShelf</SectionTitle>
    {started && u.at && u.at !== started && <Notice tone="info"><div className={s.reload}>ComfyShelf was updated. Reload the page to use the new version.
      <Button size="xs" onClick={() => window.location.reload()}>Reload</Button></div></Notice>}
    {u.error ? <Hint>{u.error}</Hint>
      : !u.behind ? <Hint>Up to date. This version is {u.at}, from {day(u.date)}.</Hint>
      : <><Hint>{plural(u.behind, 'change')} since this version ({u.at}, from {day(u.date)}).</Hint>
        <ul className={s.changes}>{(u.changes ?? []).map((c, i) => <li key={i} title={c}>{c}</li>)}
          {u.behind > (u.changes ?? []).length && <li>and {u.behind - (u.changes ?? []).length} more</li>}</ul></>}
  </>;
}

const COMFY = 'comfyui';
function Engine({ u, busy }: { u: Updates; busy: boolean }) {
  const [off, setOff] = useState<Set<string>>(new Set());  // newer, but not wanted now
  const packs = u.packs.filter(p => p.latest), failed = u.packs.filter(p => p.error), same = u.packs.length - packs.length - failed.length;
  const rows = [...(u.comfyui.newer ? [{ id: COMFY, name: 'ComfyUI', from: u.comfyui.now ?? '?', to: u.comfyui.latest!, link: 'https://github.com/comfyanonymous/ComfyUI/releases' }] : []),
    ...packs.map(p => ({ id: p.url, name: p.dir, from: p.now.slice(0, 7), to: p.latest!.slice(0, 7), link: changesOf(p.url, p.now, p.latest!) }))];
  const picked = rows.filter(r => !off.has(r.id));
  const tick = (id: string, on: boolean) => setOff(o => { const n = new Set(o); if (on) n.delete(id); else n.add(id); return n; });
  const go = async () => {
    if (!await ask({ title: `Update ${picked.length === 1 ? picked[0].name : plural(picked.length, 'part')} of the engine?`, action: 'Update',
      message: 'The engine will be rebuilt and restarted. Any running job will be cancelled. Waiting jobs stay in the queue.' })) return;
    await updateEngine(picked.some(r => r.id === COMFY) ? u.comfyui.latest! : null, Object.fromEntries(packs.filter(p => !off.has(p.url)).map(p => [p.url, p.latest!]))).catch(toastError);
  };
  return <>
    <SectionTitle extra={<Button size="xs" tone="primary" disabled={busy || !picked.length} onClick={() => void go()}>Update engine</Button>} apart>Engine</SectionTitle>
    {!!rows.length && <Table stacked><tbody>{rows.map(r => <tr key={r.id}>
      <td><Check checked={!off.has(r.id)} onChange={v => tick(r.id, v)} label={r.name} /></td>
      <td className={s.versions}>{r.from} → {r.to}</td>
      <td data-end><Link href={r.link} size="xs">Changes</Link></td>
    </tr>)}</tbody></Table>}
    {!u.comfyui.newer && !u.comfyui.error && <Hint>ComfyUI {u.comfyui.now} is the latest release.</Hint>}
    {same > 0 && <Hint>{plural(same, 'node pack is', 'node packs are')} up to date.</Hint>}
    {u.comfyui.error && <Hint>{u.comfyui.error}</Hint>}
    {failed.map(p => <Hint key={p.url}>{p.error}</Hint>)}
  </>;
}

/** What the builder does now, or how its last update ended, with its log. */
function Progress() {
  const { data: b } = useBuild();
  if (!b || (!b.running && b.ok !== false) || !b.log.length && !b.running) return null;
  return <div className={s.work}>
    {b.running ? <span className={s.doing}>{task(b.task).doing}…<ProgressBar w={120} value={100} animated /></span> : <span className="bad">{failedText(b.task)}</span>}
    <TextBlock maxHeight="26vh" follow>{b.log.join('\n')}</TextBlock>
  </div>;
}

export function UpdateWindow() {
  const open = useSession(x => x.updates), set = useSession(x => x.set);
  const { data: u, error, isFetching } = useUpdates(open), { data: b } = useBuild();
  const [looking, setLooking] = useState(false);
  const again = () => { setLooking(true); void lookAgain().catch(toastError).finally(() => setLooking(false)); };
  const busy = !!b?.running;
  return <Dialog opened={open} onClose={() => set({ updates: false })} title="Update" size={720}>
    <div className={s.body}>
      <div className={s.top}>
        <Hint>{looking || (isFetching && !u) ? 'Looking for updates…' : u ? `Checked at ${new Date(u.checked * 1000).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}` : ''}</Hint>
        <Button size="xs" disabled={looking || busy} loading={looking} onClick={again}>Check again</Button>
      </div>
      {error && !u && <Notice>{String((error as Error).message)}</Notice>}
      {!u && !error && <ProgressBar value={100} animated />}
      {u && <><Shelf u={u.shelf} busy={busy} /><Engine u={u} busy={busy} /></>}
      <Progress />
    </div>
  </Dialog>;
}
