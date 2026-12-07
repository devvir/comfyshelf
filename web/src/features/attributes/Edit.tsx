// Giving attributes to images (their own, or their prompt's for those set on the prompt) or to queued jobs (theirs:
// the images each makes get them, over their prompt's; jobqueue.give).
// One window, Attributes: a field for each attribute the user shows in the side panel, each its type's (ui.tsx); one
// the user put in the menu is there instead, an entry of its own.
// Only the fields changed are saved, so a field where the images differ ("Mixed") stays as each image has it.
// A shortcut (Settings: the menu) or a value in the side panel opens the same window with that attribute alone.
import { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Group, Loader } from '@mantine/core';
import { client, ok } from '../../api/client';
import { refresh, useFacetValues } from '../../api/queries';
import type { Card } from '../../api/types';
import { session, useSession } from '../../store/session';
import { settle } from '../gallery/settle';
import { Button, Dialog, FormGrid, FormRow, Segmented, toast, toastError } from '../../ui';
import { known, useAttributes, type Attribute } from './api';
import { EditorOf, hintOf } from './ui';

type Scope = 'prompt' | 'images';
type Entry = { label: string; run: () => void };  // a menu's entry, or a selection bar's
type Change = { value: unknown } | { inherit: true };
const close = () => session().set({ edit: null });
const open = (edit: { attr?: string; images?: Card[]; jobs?: string[] }) => session().set({ edit });

/** The attributes in the Attributes window: those people give that the user shows in the side panel, except those
 *  the user put in the menu (one place or the other). */
export const inWindow = (all: Attribute[], _jobs = false) => all.filter(a => a.settable && a.show.panel && a.show.menu == null);

/** Shortcuts: the attributes the user put in the menu (Settings), in that order. */
export const inMenu = (all: Attribute[], _jobs = false) => all.filter(a => a.settable && a.show.menu != null)
  .sort((a, b) => a.show.menu! - b.show.menu!);

const entries = (all: Attribute[], jobs: boolean, go: (attr?: string) => void): Entry[] => [
  ...(inWindow(all, jobs).length ? [{ label: 'Attributes...', run: () => go() }] : []),
  ...inMenu(all, jobs).map(a => ({ label: `${a.label}...`, run: () => go(a.id) })),
];

/** A menu's entries for images: Attributes, then the shortcuts. */
export const imageEntries = (images: Card[]): Entry[] => entries(known(), false, attr => open({ attr, images }));
/** A menu's entries for queued jobs: their prompts'. */
export const jobEntries = (jobs: string[]): Entry[] => entries(known(), true, attr => open({ attr, jobs }));

/** A queued job's buttons: Attributes, then the shortcuts. */
export function JobButtons({ id }: { id: string }) {
  const all = useAttributes() ?? [];
  return <>{entries(all, true, attr => open({ attr, jobs: [id] })).map(e => <Button key={e.label} size="compact-sm" onClick={e.run}>{e.label}</Button>)}</>;
}

const NOTHING = (a: Attribute) => (a.many ? [] : '');
const isEmpty = (v: unknown) => v === '' || v == null || (Array.isArray(v) && !v.length);

/** The images' value: the same for all (their default shown as empty), or mixed. */
export function startOf(a: Attribute, images: Valued[]): { value: unknown; mixed: boolean } {
  const vals = images.map(i => i.attrs?.[a.id]?.value ?? null);
  if (new Set(vals.map(v => JSON.stringify(v))).size > 1) return { value: NOTHING(a), mixed: true };
  const v = vals[0];
  return { value: v === a.options.default || v == null ? NOTHING(a) : v, mixed: false };
}

function Field({ a, value, placeholder, onChange }: { a: Attribute; value: unknown; placeholder?: string; onChange: (v: unknown) => void }) {
  const { data } = useFacetValues(a.key, '', false);
  return <EditorOf a={a} value={value} onChange={onChange} placeholder={placeholder} known={(data?.items ?? []).map(o => String(o.value))} />;
}

type Valued = { attrs?: Record<string, { value?: unknown; own?: boolean }> };  // a card, or a job's values

export function EditAttribute() {
  const target = useSession(x => x.edit), all = useAttributes();
  const images = useMemo(() => target?.images ?? [], [target]), jobs = target?.jobs ?? null;
  const jobVals = useQuery({ queryKey: ['job-attrs', jobs], enabled: !!jobs, staleTime: 0,
    queryFn: () => ok(client.GET('/api/attributes/jobs', { params: { query: { ids: jobs! } } })) }).data;
  const items: Valued[] = jobs ? (jobVals?.jobs as Valued[] | undefined) ?? [] : images;
  const attrs = useMemo(() => (all ?? []).filter(a => target?.attr ? a.id === target.attr && a.settable : inWindow([a], !!jobs).length),
    [all, target, jobs]);
  const prompts = [...new Set(images.map(i => i.prompt_hash).filter((h): h is string => !!h))];
  const ownOf = (a: Attribute) => a.on_prompt && items.some(i => i.attrs?.[a.id]?.own);
  const anyOwn = attrs.some(ownOf);
  const [scope, setScope] = useState<Scope>('prompt'), [changes, setChanges] = useState<Record<string, Change>>({});
  useEffect(() => {
    if (!target) return;
    setScope(jobs || (!anyOwn && prompts.length) ? 'prompt' : 'images');
    setChanges({});
  }, [target]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!target || !all || !attrs.length || (!jobs && !images.length)) return null;
  const n = jobs ? jobs.length : images.length;
  const sub = jobs ? `${n} job${n === 1 ? '' : 's'}` : `${n} image${n === 1 ? '' : 's'}`;
  if (jobs && !jobVals) return <Dialog opened onClose={close} title={target.attr ? attrs[0].label : 'Attributes'} subtitle={sub} size={560}>
    <Group justify="center" p="lg"><Loader size="sm" /></Group></Dialog>;

  const onPrompt = attrs.some(a => a.on_prompt);
  const toPrompt = (a: Attribute) => !!jobs || (a.on_prompt && scope === 'prompt');
  const shown = (a: Attribute) => {
    const ch = changes[a.id];
    if (ch && 'value' in ch) return { value: ch.value, placeholder: undefined };
    if (ch) return { value: NOTHING(a), placeholder: "The prompt's" };
    const s = startOf(a, items);
    return { value: s.value, placeholder: s.mixed ? 'Mixed' : undefined };
  };
  const save = async () => {
    try {
      for (const a of attrs) {
        const ch = changes[a.id];
        if (!ch) continue;
        const to = jobs ? { jobs } : toPrompt(a) ? { prompts } : { images: images.map(i => i.id) };
        const body = 'inherit' in ch ? { inherit: true } : { value: !a.many && isEmpty(ch.value) ? null : typeof ch.value === 'string' ? ch.value.trim() : ch.value };
        await ok(client.PUT('/api/attributes/{id}/values', { params: { path: { id: a.id } }, body: { ...to, ...body } }));
      }
      refresh.queue();
      if (!jobs) await settle(images.map(i => i.id));  // a card changed out of the filters stays, dimmed
      close(); toast('Saved');
    } catch (e) { toastError(e); }
  };
  const title = target.attr ? attrs[0].label : 'Attributes';
  return <Dialog opened onClose={close} title={title} subtitle={sub} size={560}>
    <FormGrid>
      {!jobs && onPrompt && <FormRow label="For">
        <Segmented<Scope> data={[{ value: 'prompt', label: prompts.length > 1 ? `Their ${prompts.length} prompts` : 'Its prompt', disabled: !prompts.length },
          ['images', n === 1 ? 'This image' : 'These images']]} value={scope} onChange={setScope} />
      </FormRow>}
      {attrs.map(a => {
        const { value, placeholder } = shown(a);
        const back = (jobs || scope === 'images') && ownOf(a) && !(changes[a.id] && 'inherit' in changes[a.id]);
        return <FormRow key={a.id} label={a.label} hint={!toPrompt(a) && scope === 'prompt' && !jobs ? 'Each image' : hintOf(a)}>
          <Group gap="xs" wrap="nowrap" align="flex-start">
            <Field a={a} value={value} placeholder={placeholder} onChange={v => setChanges(c => ({ ...c, [a.id]: { value: v } }))} />
            {back && <Button size="compact-sm" onClick={() => setChanges(c => ({ ...c, [a.id]: { inherit: true } }))}>Use the prompt's</Button>}
          </Group>
        </FormRow>;
      })}
    </FormGrid>
    <Group justify="flex-end" gap="sm" mt="md">
      <Button onClick={close}>Cancel</Button>
      <Button tone="primary" disabled={!Object.keys(changes).length} onClick={save}>Save</Button>
    </Group>
  </Dialog>;
}
