// Many prompts rewritten at once (Library > Prompts): each one's result to read and correct, then kept, so the
// prompt helper learns from the corrections, and copied to be used elsewhere (one prompt per line).
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { SAFETY, queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { useEvent } from '../../lib/events';
import { Button, copy, Dialog, Dropdown, Group, Hint, Notice, Table, tableText, TextArea, toast, toastError } from '../../ui';
import { useHelper } from './RewriteWindow';
import { plural } from '../../lib/format';

type Rewrite = components['schemas']['PromptRewrite'];

function useRewrites(ids: number[]) {
  const key = ['prompting', 'rewrites', ids.join(',')];
  useEvent('prompt.rewritten', e => { if (ids.includes(e.data?.id as number)) void queryClient.invalidateQueries({ queryKey: key }); });
  return useQuery({ queryKey: key, enabled: ids.length > 0,
    queryFn: () => ok(client.GET('/api/prompting/rewrites', { params: { query: { ids: ids.join(',') } } })) as Promise<Rewrite[]>,
    refetchInterval: q => (q.state.data?.some(r => r.state === 'waiting') ? SAFETY() : false) });  // prompt.rewritten says when each is answered
}

export function BatchRewrite({ texts, onClose }: { texts: string[]; onClose: () => void }) {
  const { data: helper } = useHelper(true);
  const [style, setStyle] = useState<string | null>(null), [ids, setIds] = useState<number[]>([]);
  const [edits, setEdits] = useState<Record<number, string>>({}), [kept, setKept] = useState(false);
  const { data: rows } = useRewrites(ids);
  const chosen = style ?? helper?.styles.find(s => s.families.includes('*'))?.id ?? null;
  const options = useMemo(() => (helper?.styles ?? []).map(s => ({ value: s.id, label: s.label })), [helper]);
  const writing = ids.length > 0 && (!rows || rows.some(r => r.state === 'waiting'));
  const done = (rows ?? []).filter(r => r.state === 'done');
  const text = (r: Rewrite) => edits[r.id] ?? r.result ?? '';
  const start = async () => {
    try { setIds((await ok(client.POST('/api/prompting/rewrites', { body: { texts, style: chosen } }))).map(r => r.id)); setEdits({}); setKept(false); }
    catch (e) { toastError(e); }
  };
  const keep = async () => {
    try {
      for (const r of done) await ok(client.POST('/api/prompting/rewrite/{rid}/use', { params: { path: { rid: r.id } }, body: { final: text(r) } }));
      setKept(true);
      toast(`${plural(done.length, 'prompt')} kept. The next rewrites learn from them.`);
      void queryClient.invalidateQueries({ queryKey: ['prompting'] });
    } catch (e) { toastError(e); }
  };
  const m = helper?.model;
  return <Dialog opened onClose={onClose} title="Rewrite prompts" subtitle={`${plural(texts.length, 'prompt')}`} size={1100}>
    {m && !m.here && <Notice tone="warn">The prompt helper needs {m.name} in the {m.folder} folder. New task's prompt helper offers the download.</Notice>}
    <Group justify="space-between" mb="sm">
      <Dropdown w={220} data={options} value={chosen} onChange={setStyle} aria-label="Style" />
      <Group gap={8}>
        <Button loading={writing} disabled={!m?.here} tone={ids.length ? 'default' : 'primary'} onClick={start}>{ids.length ? 'Rewrite again' : 'Rewrite'}</Button>
        <Button disabled={!done.length} onClick={() => copy(done.map(text).join('\n'), 'Prompts')}>Copy all</Button>
        <Button tone="primary" disabled={!done.length || writing || kept} onClick={keep}>{kept ? 'Kept' : 'Keep all'}</Button>
      </Group>
    </Group>
    <Table fixed><thead><tr><th style={{ width: '38%' }}>Prompt</th><th>Rewritten</th></tr></thead>
      <tbody>{(rows ?? texts.map((t, i) => ({ id: -i - 1, source: t, state: '', result: null, error: null } as unknown as Rewrite))).map(r => <tr key={r.id}>
        <td><span className={tableText.prompt} title={r.source}>{r.source}</span></td>
        <td>{r.state === 'done' ? <TextArea minRows={2} maxRows={6} value={text(r)} aria-label={`Rewritten: ${r.source.slice(0, 40)}`}
              onChange={v => { setEdits(x => ({ ...x, [r.id]: v })); setKept(false); }} />
          : r.state === 'failed' ? <Hint tone="error">{r.error}</Hint> : r.state === 'waiting' ? <Hint>Writing…</Hint> : null}</td>
      </tr>)}</tbody></Table>
  </Dialog>;
}
