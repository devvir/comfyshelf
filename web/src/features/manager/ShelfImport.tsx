// Importing another ComfyShelf (Tools > Import, notes/design/import.md): its address and root's password, a check that
// counts what each kind would bring, a box per kind, the questions that apply, then one Import that fetches and
// merges. It only adds to this install. The server does the work; this page follows it ("import.changed").
import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { SAFETY } from '../../api/queries';
import type { components } from '../../api/schema';
import { bytes, count, plural } from '../../lib/format';
import { useEvent } from '../../lib/events';
import css from './ManagerView.module.css';
import { Button, Check, Dropdown, Group, Hint, Notice, ProgressBar, SectionTitle, Segmented, Table, TextField, toastError } from '../../ui';

type State = components['schemas']['ShelfImportState'];
type Question = components['schemas']['ShelfImportQuestion'];

const KINDS: Record<string, string> = {
  images: 'Images and videos', artifacts: 'Artifacts', details: 'Their details', rewrites: 'Prompt helper corrections',
  inspections: 'Inspect results and scores', users: 'Users and their spaces',
  models: 'Models', workflows: 'Workflows and templates', uploads: 'Uploads', packs: 'Node packs', times: 'Generation times',
  queue: 'Queued jobs', trash: 'Images and videos in the trash',
};
const STEPS: Record<string, string> = { ...KINDS, templates: 'Templates', workflows: 'Workflows' };  // what the merge reports as it goes
const HINTS: Record<string, string> = {
  artifacts: 'What jobs kept along the way, and originals', details: 'Collections, tags, stars, attributes, prompt names, notes',
  rewrites: 'What the prompt helper learned', users: 'With their passwords',
  packs: 'Built in at the next Apply', times: 'For the queue\'s estimates', queue: 'At the end of this queue',
};
const RUNNING = ['checking', 'fetching', 'applying'];

const changedSaid = (n: number) => `${count(n)} ${n === 1 ? 'file' : 'files'} changed on the other ComfyShelf after the check and ${n === 1 ? 'was' : 'were'} not imported. Check again to bring ${n === 1 ? 'it' : 'them'}.`;

/** What a kind would bring, in short. */
function brings(kind: string, k: NonNullable<State['kinds']>[string]) {
  if (!k.n) return 'None';
  if (kind === 'users') return `${count(k.n)}, ${count(k.new ?? 0)} new`;
  if (k.fetch == null) return count(k.n);
  return k.fetch ? `${count(k.n)}, ${count(k.fetch)} to fetch (${bytes(k.bytes)})` : `${count(k.n)}, all here`;
}

const names = (items: string[]) => items.length <= 3 ? items.join(', ') : `${items.slice(0, 3).join(', ')} and ${items.length - 3} more`;

/** A question as the page asks it, and its answers' labels. */
function asked(q: Question): [string, string[]] {
  const items = q.items ?? [], n = items.length || q.n || 0;
  switch (q.id) {
    case 'users': return [`${plural(n, 'user is', 'users are')} on both installs: ${names(items)}. Are they the same people?`, ['Same people', 'Different people']];
    case 'details': return [`${plural(n, 'image or prompt has', 'images or prompts have')} a different value on each install.`, ['Keep this install\'s', 'Take the imported ones']];
    case 'attributes': return [`${plural(n, 'attribute is', 'attributes are')} defined differently on each install: ${names(items)}.`, ['Keep this install\'s', 'Import theirs as a second one']];
    case 'packs': return [`${plural(n, 'node pack is', 'node packs are')} at another version there: ${names(items.map(u => u.split('/').pop() ?? u))}.`, ['Keep this install\'s', 'Take theirs']];
    default: return [`${plural(n, `${q.id.replace(/s$/, '')} has`, `${q.id} have`)} the same name here and another content there: ${names(items)}.`, ['Keep both', 'Skip theirs']];
  }
}

export function ShelfImport() {
  const { data: s, refetch } = useQuery({ queryKey: ['shelf-import'], queryFn: () => ok(client.GET('/api/import')),
    refetchInterval: q => RUNNING.includes(q.state.data?.stage ?? '') ? SAFETY() : false });  // import.changed says when it moves on; this, if one is missed
  useEvent('import.changed', () => void refetch());
  const [address, setAddress] = useState(''), [password, setPassword] = useState(''), [sending, setSending] = useState('');
  useEffect(() => { if (s?.address && !address) setAddress(s.address); }, [s?.address]);  // eslint-disable-line react-hooks/exhaustive-deps
  const nearby = useQuery({ queryKey: ['shelf-import-nearby'], queryFn: () => ok(client.GET('/api/import/nearby')), staleTime: Infinity, refetchOnWindowFocus: false });
  const { data: spaces } = useQuery({ queryKey: ['profiles'], queryFn: () => ok(client.GET('/api/profiles')), enabled: s?.stage === 'ready' && !s.choices?.users });
  const stage = s?.stage ?? null, running = RUNNING.includes(stage ?? '');
  const send = async (what: string, call: () => Promise<unknown>) => {
    setSending(what);
    try { await call(); await refetch(); } catch (e) { toastError(e); }
    setSending('');
  };
  const check = () => send('check', () => ok(client.POST('/api/import/check', { body: { address: address.trim(), password } })));
  const choose = (body: { choices?: Record<string, boolean>; answers?: Record<string, string>; into?: number }) =>
    send('choose', () => ok(client.PUT('/api/import/choices', { body: { choices: {}, answers: {}, ...body } })));
  const start = () => send('start', () => ok(client.POST('/api/import/start')));
  const stop = () => send('stop', () => ok(client.POST('/api/import/stop')));
  const forget = () => send('forget', () => ok(client.DELETE('/api/import')));
  const kinds = s?.kinds ?? {}, choices = s?.choices ?? {}, questions = s?.questions ?? [], room = s?.room ?? [];
  const can = Object.entries(kinds).filter(([, v]) => v.n).map(([k]) => k), on = can.filter(k => choices[k]).length;  // what there is to import, and how much of it is chosen
  const ticked = Object.values(choices).some(Boolean);
  const choosing = stage === 'ready' || (stage === 'failed' && s?.failed !== 'checking');
  const p = s?.progress;
  return <>
    <SectionTitle>Import another ComfyShelf</SectionTitle>
    <Group gap="sm" align="flex-end">
      <TextField label="ComfyShelf address" placeholder="http://laptop:8865" value={address} onChange={setAddress} w={300} maw="100%" disabled={running} />
      <TextField type="password" label="Root's password there" value={password} onChange={setPassword} onCommit={() => address.trim() && !running && !sending && check()} w={220} disabled={running} autoComplete="off" />
      <Button loading={stage === 'checking' || sending === 'check'} disabled={!address.trim() || (running && stage !== 'checking')} onClick={check}>Check</Button>
      {stage === 'checking' && <Button loading={sending === 'stop'} onClick={stop}>Stop</Button>}
    </Group>
    <Group gap="xs" mt={6} mih={30}>
      {nearby.data?.length
        ? <><Hint>On this network</Hint>{nearby.data.map(n => {
            const where = n.address.replace(/^https?:\/\//, '');
            return <Button key={n.address} size="xs" disabled={running} onClick={() => setAddress(n.address)}>{n.name ? `${n.name} · ${where}` : where}</Button>;
          })}</>
        : <Hint>{nearby.isFetching ? 'Looking on this network' : 'No other ComfyShelf on this network'}</Hint>}
      <Button size="xs" loading={nearby.isFetching} onClick={() => nearby.refetch()}>Look again</Button>
    </Group>
    {stage === 'failed' && s?.error && <Notice tone="warn">{s.error}</Notice>}
    {s && choosing && Object.keys(kinds).length > 0 && <>
      <Table className={css.importKinds}><thead><tr>
        <td style={{ width: 1 }}><Check aria-label="All" checked={can.length > 0 && on === can.length} indeterminate={on > 0 && on < can.length}
          disabled={!can.length || !!sending} onChange={() => choose({ choices: Object.fromEntries(can.map(k => [k, on < can.length])) })} /></td>
        <td>All</td><td />
      </tr></thead><tbody>{Object.entries(kinds).map(([k, v]) => <tr key={k}>
        <td style={{ width: 1 }}><Check aria-label={KINDS[k] ?? k} checked={!!choices[k]} disabled={!v.n || !!sending}
          onChange={on => choose({ choices: { [k]: on } })} /></td>
        <td>{KINDS[k] ?? k}{HINTS[k] && <Hint>{HINTS[k]}</Hint>}</td>
        <td style={{ textAlign: 'right' }}><Hint>{brings(k, v)}</Hint></td>
      </tr>)}</tbody></Table>
      {!choices.users && choices.images && <Group gap="sm" mt="sm">
        <Dropdown label="Images go into" w={260} value={s.into != null ? String(s.into) : String(spaces?.find(x => x.own)?.id ?? '')}
          data={(spaces ?? []).map(x => ({ value: String(x.id), label: x.name }))} onChange={v => v && choose({ into: Number(v) })} />
      </Group>}
      {questions.filter(q => choices[q.about]).map(q => {
        const [text, labels] = asked(q);
        return <Group key={q.id} gap="sm" mt="sm" wrap="nowrap" justify="space-between">
          <span>{text}</span>
          <Segmented size="xs" value={q.answer} data={q.answers.map((a, i) => [a, labels[i] ?? a] as [string, string])} onChange={a => choose({ answers: { [q.id]: a } })} />
        </Group>;
      })}
      {room.map(r => <Notice key={r} tone="warn">{r}</Notice>)}
      <Group gap="sm" mt="md">
        <Button tone="primary" disabled={!ticked || room.length > 0 || (!!sending && sending !== 'start')} loading={sending === 'start'} onClick={start}>Import</Button>
        <Button disabled={!!sending} onClick={forget}>Cancel</Button>
      </Group>
    </>}
    {stage === 'fetching' && <Group gap="sm" mt="md">
      <ProgressBar w={240} value={p?.bytes ? 100 * p.done_bytes / p.bytes : 0} />
      <Hint>{p ? `${count(p.done_files)} of ${count(p.files)} files · ${bytes(p.done_bytes)} of ${bytes(p.bytes)}` : 'Starting'}</Hint>
      <Button size="xs" loading={sending === 'stop'} onClick={stop}>Stop</Button>
    </Group>}
    {stage === 'applying' && <Group gap="sm" mt="md"><ProgressBar w={240} value={100} animated /><Hint>Adding {(STEPS[s?.step ?? ''] ?? s?.step ?? '').toLowerCase()}</Hint></Group>}
    {stage === 'done' && s?.applied && <>
      <Notice tone="info" title="ComfyShelf imported">{Object.entries(s.applied).filter(([, n]) => n > 0).map(([k, n]) => `${STEPS[k] ?? k}: ${count(n)}`).join(' · ') || 'Everything was here already.'}
        {!!s.progress?.changed && <><br />{changedSaid(s.progress.changed)}</>}</Notice>
      <Button disabled={!!sending} onClick={forget}>Done</Button>
    </>}
  </>;
}
