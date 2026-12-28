// The prompt helper's window (app/prompting): your words, in any language, rewritten for the model family by a small
// language model in the engine. The result can be edited before it is used; the prompt used is what the next
// rewrites of that style learn from.
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { SAFETY, queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { useEvent } from '../../lib/events';
import { Button, Collapsible, Dialog, Dropdown, Group, Hint, Notice, SectionTitle, TextArea, TextBlock, toastError, useHeldStatus } from '../../ui';
import { download } from '../manager/actions';
import { openTexts } from '../texts/open';
import { WrittenSoFar } from './Written';

type Helper = components['schemas']['PromptHelper'];
type Rewrite = components['schemas']['PromptRewrite'];
const KEY = 'prompting';

export const useHelper = (on: boolean) => useQuery({ queryKey: [KEY], enabled: on, staleTime: 30_000,
  queryFn: () => ok(client.GET('/api/prompting')) as Promise<Helper> });

/** The style for a family: the one that names it, else the one for every family. */
export const styleFor = (h: Helper | undefined, family: string | null | undefined) =>
  h?.styles.find(s => family && s.families.includes(family))?.id ?? h?.styles.find(s => s.families.includes('*'))?.id ?? null;

const WRITER = 'comfyshelf.prompting.writer', ENGINE = 'engine';

function useRewrite(id: number | null) {
  useEvent('prompt.rewritten', e => { if (e.data?.id === id) void queryClient.invalidateQueries({ queryKey: [KEY, 'rewrite', id] }); });
  return useQuery({ queryKey: [KEY, 'rewrite', id], enabled: id != null,
    queryFn: () => ok(client.GET('/api/prompting/rewrite/{rid}', { params: { path: { rid: id! } } })) as Promise<Rewrite>,
    refetchInterval: q => (q.state.data?.state === 'waiting' ? SAFETY() : false) });  // prompt.rewritten says when it is answered
}

/** picture: describe this image's picture instead (a language model that sees writes the prompt from it); video:
 *  the prompt is for a model that makes videos. parts: split the words into this many numbered parts instead (a
 *  long video made a part at a time: #1, #2 and so on, each part's own prompt). */
export function RewriteWindow({ opened, text, family, picture, parts, onUse, onClose }: {
  opened: boolean; text: string; family: string | null; picture?: { id: number; video: boolean }; parts?: number; onUse: (prompt: string) => void; onClose: () => void;
}) {
  const { data: helper } = useHelper(opened);
  const [words, setWords] = useState(text), [style, setStyle] = useState<string | null>(null);
  const [showTold, setShowTold] = useState(false);
  // who writes: the engine's model unless the person chose another that is offered (a language model server's, a cloud
  // service's). Kept for the next time on this device. A cloud model is never chosen for them.
  const [kept, setKept] = useState(() => { try { return localStorage.getItem(WRITER) ?? ENGINE; } catch { return ENGINE; } });
  const others = picture ? [] : helper?.writers ?? [], by = others.find(w => w.file === kept);
  const choose = (v: string) => { setKept(v); try { localStorage.setItem(WRITER, v); } catch { /* not kept */ } };
  const [id, setId] = useState<number | null>(null), [edited, setEdited] = useState<string | null>(null);
  const { data: rw } = useRewrite(id);
  const chosen = style ?? styleFor(helper, family);
  const styles = useMemo(() => (helper?.styles ?? []).map(s => ({ value: s.id, label: s.label })), [helper]);
  const writing = id != null && (!rw || rw.state === 'waiting');
  const result = edited ?? rw?.result ?? '';
  const ask = async () => {
    try {
      const r = picture ? await ok(client.POST('/api/prompting/describe', { body: { image_id: picture.id, video: picture.video } }))
        : await ok(client.POST('/api/prompting/rewrite', { body: { text: words, ...(parts ? { parts } : { style: chosen }), ...(by ? { writer: by.file } : {}) } }));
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
  // put aside with its task: its pill says how far it got
  useHeldStatus(writing ? (picture ? 'Describing the picture…' : parts ? 'Splitting the story…' : 'Writing the prompt…') : rw?.result ? 'Prompt ready' : null, !writing && !!rw?.result);
  // closed before the language model answered: its job is cancelled, so it does not hold a card for nothing
  const close = () => {
    if (writing && rw?.job) void ok(client.POST('/api/queue/cancel', { body: { ids: [rw.job] } })).catch(() => {});
    else if (writing && id != null) void ok(client.POST('/api/prompting/rewrite/{rid}/stop', { params: { path: { rid: id } } })).catch(() => {});
    onClose();
  };
  const m = picture ? helper?.vision : helper?.model;
  return <Dialog opened={opened} onClose={close} title={picture ? 'Describe the picture' : parts ? `Split the story into ${parts} parts` : 'Rewrite the prompt'} size={720} onTop>
    {m && !m.here && !by && <Notice tone="warn" title={picture ? 'No language model that can see is installed' : 'The language model is not installed'}>
      {picture ? `Describing a picture needs ${m.name} in the ${m.folder} folder. LTX-2 uses the same file.`
        : `The prompt helper needs ${m.name} in the ${m.folder} folder. Z-Image uses the same file.`}
      <Group mt="xs"><Button size="xs" tone="primary" onClick={() => download(m.url, m.folder, m.name)}>Download</Button></Group>
    </Notice>}
    {picture ? <Group justify="space-between">
      <Hint>A language model looks at the picture and writes what it shows.</Hint>
      <Button size="compact-sm" title="What the language model is told" onClick={() => openTexts('prompting', 'prompting.tasks/describe')}>Instructions...</Button>
      <Button tone={rw?.result ? 'default' : 'primary'} loading={writing} disabled={!m?.here} onClick={ask} data-autofocus>
        {rw?.result ? 'Describe again' : 'Describe'}</Button>
    </Group> : <>
      <SectionTitle as="h4" aside="Any language">{parts ? 'Your story' : 'Your words'}</SectionTitle>
      <TextArea minRows={3} maxRows={8} value={words} onChange={setWords} aria-label="Your words" data-autofocus />
      <Group mt="sm" justify="space-between">
        <Group gap="xs">{parts ? <Hint>One part for each stretch of the video</Hint>
          : <Dropdown w={220} data={styles} value={chosen} onChange={v => setStyle(v)} aria-label="Style" />}
          {others.length > 0 && <Dropdown w={260} value={by?.file ?? ENGINE} onChange={v => choose(v ?? ENGINE)} aria-label="Written by"
            data={[{ value: ENGINE, label: 'On this machine, waits for a card' }, ...others.map(w => ({ value: w.file, label: w.label }))]} />}
          <Button size="compact-sm" title="What the language model is told" onClick={() => openTexts('prompting', parts ? 'prompting.tasks/parts' : `prompting.styles/${chosen}`)}>Instructions...</Button></Group>
        <Button tone={rw?.result ? 'default' : 'primary'} loading={writing} disabled={!words.trim() || !(by || m?.here)} onClick={ask}>
          {parts ? (rw?.result ? 'Split again' : 'Split') : rw?.result ? 'Rewrite again' : 'Rewrite'}</Button>
      </Group>
    </>}
    {writing && <WrittenSoFar id={id} />}
    {rw?.told && !writing && <Collapsible title="What was asked" open={showTold} onToggle={() => setShowTold(!showTold)}><TextBlock maxHeight={260}>{`${rw.told}\n\n${rw.source}`}</TextBlock></Collapsible>}
    {rw?.state === 'failed' && <Notice>{rw.error}</Notice>}
    {!writing && rw?.result != null && <>
      <SectionTitle as="h4" aside={rw.examples ? `${rw.examples} past corrections used` : undefined}>Prompt</SectionTitle>
      <TextArea minRows={parts ? 8 : 4} maxRows={parts ? 20 : 12} value={result} onChange={setEdited} aria-label="Rewritten prompt" />
      <Group mt="sm" justify="space-between">
        <Hint>{edited != null && edited !== rw.result ? 'Your changes are kept for the next rewrites.' : ''}</Hint>
        <Button tone="primary" disabled={!result.trim()} onClick={use}>Use</Button>
      </Group>
    </>}
  </Dialog>;
}
