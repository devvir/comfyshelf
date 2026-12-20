// The prompt helper's window (app/prompting): your words, in any language, rewritten for the model family by a small
// language model in the engine. The result can be edited before it is used; the prompt used is what the next
// rewrites of that style learn from.
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { SAFETY, queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { useEvent } from '../../lib/events';
import { Button, Dialog, Dropdown, Group, Hint, Notice, SectionTitle, TextArea, toastError } from '../../ui';
import { download } from '../manager/actions';

type Helper = components['schemas']['PromptHelper'];
type Rewrite = components['schemas']['PromptRewrite'];
const KEY = 'prompting';

export const useHelper = (on: boolean) => useQuery({ queryKey: [KEY], enabled: on, staleTime: 30_000,
  queryFn: () => ok(client.GET('/api/prompting')) as Promise<Helper> });

/** The style for a family: the one that names it, else the one for every family. */
export const styleFor = (h: Helper | undefined, family: string | null | undefined) =>
  h?.styles.find(s => family && s.families.includes(family))?.id ?? h?.styles.find(s => s.families.includes('*'))?.id ?? null;

function useRewrite(id: number | null) {
  useEvent('prompt.rewritten', e => { if (e.data?.id === id) void queryClient.invalidateQueries({ queryKey: [KEY, 'rewrite', id] }); });
  return useQuery({ queryKey: [KEY, 'rewrite', id], enabled: id != null,
    queryFn: () => ok(client.GET('/api/prompting/rewrite/{rid}', { params: { path: { rid: id! } } })) as Promise<Rewrite>,
    refetchInterval: q => (q.state.data?.state === 'waiting' ? SAFETY() : false) });  // prompt.rewritten says when it is answered
}

export function RewriteWindow({ opened, text, family, onUse, onClose }: {
  opened: boolean; text: string; family: string | null; onUse: (prompt: string) => void; onClose: () => void;
}) {
  const { data: helper } = useHelper(opened);
  const [words, setWords] = useState(text), [style, setStyle] = useState<string | null>(null);
  const [id, setId] = useState<number | null>(null), [edited, setEdited] = useState<string | null>(null);
  const { data: rw } = useRewrite(id);
  const chosen = style ?? styleFor(helper, family);
  const styles = useMemo(() => (helper?.styles ?? []).map(s => ({ value: s.id, label: s.label })), [helper]);
  const writing = id != null && (!rw || rw.state === 'waiting');
  const result = edited ?? rw?.result ?? '';
  const ask = async () => {
    try {
      const r = await ok(client.POST('/api/prompting/rewrite', { body: { text: words, style: chosen } }));
      setEdited(null); setId(r.id);
    } catch (e) { toastError(e); }
  };
  const use = async () => {
    try { await ok(client.POST('/api/prompting/rewrite/{rid}/use', { params: { path: { rid: id! } }, body: { final: result } })); }
    catch (e) { toastError(e); return; }
    void queryClient.invalidateQueries({ queryKey: [KEY] });
    onUse(result.trim());
    onClose();
  };
  const m = helper?.model;
  return <Dialog opened={opened} onClose={onClose} title="Rewrite the prompt" size={720} onTop>
    {m && !m.here && <Notice tone="warn" title="The language model is not installed">
      The prompt helper needs {m.name} in the {m.folder} folder. Z-Image uses the same file.
      <Group mt="xs"><Button size="xs" tone="primary" onClick={() => download(m.url, m.folder, m.name)}>Download</Button></Group>
    </Notice>}
    <SectionTitle as="h4" aside="Any language">Your words</SectionTitle>
    <TextArea minRows={3} maxRows={8} value={words} onChange={setWords} aria-label="Your words" data-autofocus />
    <Group mt="sm" justify="space-between">
      <Dropdown w={220} data={styles} value={chosen} onChange={v => setStyle(v)} aria-label="Style" />
      <Button tone={rw?.result ? 'default' : 'primary'} loading={writing} disabled={!words.trim() || !m?.here} onClick={ask}>
        {rw?.result ? 'Rewrite again' : 'Rewrite'}</Button>
    </Group>
    {rw?.state === 'failed' && <Notice>{rw.error}</Notice>}
    {rw?.result != null && <>
      <SectionTitle as="h4" aside={rw.examples ? `${rw.examples} past corrections used` : undefined}>Prompt</SectionTitle>
      <TextArea minRows={4} maxRows={12} value={result} onChange={setEdited} aria-label="Rewritten prompt" />
      <Group mt="sm" justify="space-between">
        <Hint>{edited != null && edited !== rw.result ? 'Your changes are kept for the next rewrites.' : ''}</Hint>
        <Button tone="primary" disabled={!result.trim()} onClick={use}>Use</Button>
      </Group>
    </>}
  </Dialog>;
}
