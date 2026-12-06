// An image's (or several's) collection and tags: their prompt's (every image of it), or theirs alone (over their
// prompt's, in full); back to the prompt's removes their own. A collection changed moves their files at once.
import { useEffect, useState } from 'react';
import { Group } from '@mantine/core';
import { client, ok } from '../../api/client';
import { refresh, useLabels } from '../../api/queries';
import type { Card } from '../../api/types';
import { useSession } from '../../store/session';
import { Button, Dialog, FormGrid, FormRow, Hint, Segmented, Suggest, TagsField, toast, toastError } from '../../ui';

type Scope = 'prompt' | 'images';
const close = () => useSession.getState().set({ labels: null });
export const editLabels = (images: Card[]) => useSession.getState().set({ labels: images });
/** Queued jobs: their prompts' collection and tags (the prompts recorded now if their images don't exist yet). */
export const editJobLabels = (jobs: string[], collection?: string | null, tags?: string[]) => useSession.getState().set({ labels: { jobs, collection, tags } });

export function LabelsDialog() {
  const target = useSession(x => x.labels);
  const { data } = useLabels();
  const [scope, setScope] = useState<Scope>('prompt'), [coll, setColl] = useState(''), [tags, setTags] = useState<string[]>([]);
  const jobs = target && !Array.isArray(target) ? target : null, its = Array.isArray(target) ? target : [];
  const prompts = [...new Set(its.map(i => i.prompt_hash).filter((h): h is string => !!h))];
  const own = its.some(i => i.own_collection || i.own_tags);
  useEffect(() => {
    if (!target) return;
    if (jobs) { setScope('prompt'); setColl(jobs.collection ?? ''); setTags(jobs.tags ?? []); return; }
    const first = its[0];
    setScope(own || !prompts.length ? 'images' : 'prompt');
    setColl(first.collection === 'default' ? '' : first.collection ?? ''); setTags(first.tags ?? []);
  }, [target]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!target || (!jobs && !its.length)) return null;
  const save = async (body: Record<string, unknown>) => {
    try {
      await ok(client.PUT('/api/labels', { body: jobs ? { jobs: jobs.jobs, ...body } : scope === 'prompt' ? { prompts, ...body } : { images: its.map(i => i.id), ...body } }));
      refresh.images(); refresh.queue(); close(); toast('Saved');
    } catch (e) { toastError(e); }
  };
  const n = jobs ? jobs.jobs.length : its.length;
  return <Dialog opened onClose={close} title="Collection & tags" subtitle={jobs ? `${n} job${n === 1 ? '' : 's'}: their prompts` : `${n} image${n === 1 ? '' : 's'}`} size={560}>
    <FormGrid>
    {!jobs && <FormRow label="For">
      <Segmented<Scope> data={[{ value: 'prompt', label: prompts.length > 1 ? `Their ${prompts.length} prompts` : 'Its prompt', disabled: !prompts.length },
        ['images', n === 1 ? 'This image' : 'These images']]} value={scope} onChange={setScope} />
    </FormRow>}
    <FormRow label="Collection" hint="Use / for subfolders">
      <Suggest placeholder="default" value={coll} onChange={setColl} data={data?.collections.map(c => c.name).filter(c => c !== 'default') ?? []} aria-label="Collection" />
    </FormRow>
    <FormRow label="Tags">
      <TagsField value={tags} onChange={setTags} data={data?.tags.map(t => t.name) ?? []} aria-label="Tags" />
    </FormRow>
    </FormGrid>
    {scope === 'images' && own && <Hint mt="xs">Some have their own</Hint>}
    <Group justify="space-between" mt="md">
      {scope === 'images' && own ? <Button onClick={() => save({ inherit: ['collection', 'tags'] })}>Use the prompt's</Button> : <span />}
      <Group gap="sm"><Button onClick={close}>Cancel</Button>
        <Button tone="primary" onClick={() => save({ collection: coll.trim() || null, tags })}>Save</Button></Group>
    </Group>
  </Dialog>;
}
