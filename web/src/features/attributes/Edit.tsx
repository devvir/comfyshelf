// Giving an attribute to images (their own, or their prompt's for one set on the prompt) or to queued jobs' prompts:
// one window for any attribute, its field its type's (ui.tsx). The menus' entries for it come from here too.
import { useEffect, useState } from 'react';
import { Group } from '@mantine/core';
import { client, ok } from '../../api/client';
import { refresh, useFacetValues } from '../../api/queries';
import type { Card } from '../../api/types';
import { session, useSession } from '../../store/session';
import { Button, Dialog, FormGrid, FormRow, Hint, Segmented, toast, toastError } from '../../ui';
import { known, useAttributes, type Attribute } from './api';
import { EditorOf, hintOf } from './ui';

type Scope = 'prompt' | 'images';
type Entry = { label: string; run: () => void };  // a menu's entry, or a selection bar's
const close = () => session().set({ edit: null });

/** The attributes people give from a menu, in the order Settings gives them; for jobs, those set on the prompt. */
export const inMenu = (all: Attribute[], jobs = false) => all.filter(a => a.settable && a.show.menu != null && (!jobs || a.on_prompt))
  .sort((a, b) => a.show.menu! - b.show.menu!);

/** A menu's entries for images: one per attribute, each opening its window. */
export const imageEntries = (images: Card[]): Entry[] => inMenu(known()).map(a => ({ label: `${a.label}...`, run: () => session().set({ edit: { attr: a.id, images } }) }));
/** A menu's entries for queued jobs: their prompts'. */
export const jobEntries = (jobs: string[]): Entry[] => inMenu(known(), true).map(a => ({ label: `${a.label}...`, run: () => session().set({ edit: { attr: a.id, jobs } }) }));

/** A queued job's buttons, one per attribute set on the prompt. */
export function JobButtons({ id }: { id: string }) {
  const all = useAttributes();
  return <>{inMenu(all ?? [], true).map(a => <Button key={a.id} size="compact-sm" onClick={() => session().set({ edit: { attr: a.id, jobs: [id] } })}>{a.label}...</Button>)}</>;
}

/** The value to start from: the first image's (its default shown as empty). */
function startValue(a: Attribute, images: Card[]): unknown {
  const v = images[0]?.attrs?.[a.id]?.value;
  return v === a.options.default ? '' : v ?? (a.many ? [] : '');
}

export function EditAttribute() {
  const target = useSession(x => x.edit), all = useAttributes();
  const a = all?.find(x => x.id === target?.attr);
  const { data } = useFacetValues(a?.key ?? '', '', false);
  const [scope, setScope] = useState<Scope>('prompt'), [value, setValue] = useState<unknown>('');
  const images = target?.images ?? [], jobs = target?.jobs ?? null;
  const prompts = [...new Set(images.map(i => i.prompt_hash).filter((h): h is string => !!h))];
  const own = !!a && images.some(i => i.attrs?.[a.id]?.own);
  useEffect(() => {
    if (!target || !a) return;
    setScope(jobs || (a.on_prompt && !own && prompts.length) ? 'prompt' : 'images');
    setValue(jobs ? (a.many ? [] : '') : startValue(a, images));
  }, [target, a?.id]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!target || !a || (!jobs && !images.length)) return null;
  const to = jobs ? { jobs } : scope === 'prompt' ? { prompts } : { images: images.map(i => i.id) };
  const save = async (body: { value?: unknown; inherit?: boolean }) => {
    try {
      await ok(client.PUT('/api/attributes/{id}/values', { params: { path: { id: a.id } }, body: { ...to, ...body } }));
      refresh.images(); refresh.queue(); close(); toast('Saved');
    } catch (e) { toastError(e); }
  };
  const n = jobs ? jobs.length : images.length;
  const empty = value === '' || (Array.isArray(value) && !value.length);
  return <Dialog opened onClose={close} title={a.label} subtitle={jobs ? `${n} job${n === 1 ? '' : 's'}: their prompts` : `${n} image${n === 1 ? '' : 's'}`} size={560}>
    <FormGrid>
      {!jobs && a.on_prompt && <FormRow label="For">
        <Segmented<Scope> data={[{ value: 'prompt', label: prompts.length > 1 ? `Their ${prompts.length} prompts` : 'Its prompt', disabled: !prompts.length },
          ['images', n === 1 ? 'This image' : 'These images']]} value={scope} onChange={setScope} />
      </FormRow>}
      <FormRow label={a.label} hint={hintOf(a)}>
        <EditorOf a={a} value={value} onChange={setValue} known={(data?.items ?? []).map(o => String(o.value))} />
      </FormRow>
    </FormGrid>
    {scope === 'images' && own && <Hint mt="xs">Some have their own</Hint>}
    <Group justify="space-between" mt="md">
      {scope === 'images' && own ? <Button onClick={() => save({ inherit: true })}>Use the prompt's</Button> : <span />}
      <Group gap="sm"><Button onClick={close}>Cancel</Button>
        <Button tone="primary" onClick={() => save({ value: !a.many && empty ? null : typeof value === 'string' ? value.trim() : value })}>Save</Button></Group>
    </Group>
  </Dialog>;
}
