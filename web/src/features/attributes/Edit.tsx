// The Attributes window: giving attributes to images, or to queued jobs.
// An attribute set on the prompt (collection, tags) is given to the prompt: every image of it has it. Only from images
// (never from the queue) can it be overridden instead, for those images alone; an override is always marked as one,
// with "Use the prompt's" to remove it. Other attributes belong to each image (or go with a job to its images).
// One field for each attribute the user shows in the side panel; one the user put in the menu is there instead.
// Only the fields changed are saved, so a field where the selection differs ("Mixed") stays as each has it.
import { noun, plural } from '../../lib/format';
import { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Group, Loader } from '../../ui';
import { client, errorText, ok } from '../../api/client';
import { queryClient, refresh, useFacetValues } from '../../api/queries';
import { hopeful, over, type Layer } from '../../api/hopeful';
import { K } from '../../api/keys';
import type { Card, ImagesPage } from '../../api/types';
import { session, useSession } from '../../store/session';
import { settle } from '../../app/settle';
import { Button, Dialog, FormGrid, FormRow, Notice, Tag, toast, toastError } from '../../ui';
import { known, useAttributes, type Attribute } from './api';
import { EditorOf, hintOf } from './ui';

type Entry = { id?: string; label: string; run: () => void };  // a menu's entry, or a selection bar's
type Shared = Record<string, { value?: unknown; mixed?: boolean }>;
/** A field's change: a value for the prompt (or the image) or an override; or the override removed. */
type Change = { value?: unknown; dropOverride?: boolean };
const close = () => session().set({ edit: null });
const open = (edit: { attr?: string; images: Card[] }) => session().set({ edit });

/** The attributes in the Attributes window: those people give that the user shows in the side panel, except those
 *  the user put in the menu (one place or the other). */
export const inWindow = (all: Attribute[]) => all.filter(a => a.settable && a.show.panel && a.show.menu == null);

/** Shortcuts: the attributes the user put in the menu (Settings), in that order. */
export const inMenu = (all: Attribute[]) => all.filter(a => a.settable && a.show.menu != null).sort((a, b) => a.show.menu! - b.show.menu!);

const entries = (all: Attribute[], go: (attr?: string) => void): Entry[] => [
  ...(inWindow(all).length ? [{ id: 'image.attributes', label: 'Attributes...', run: () => go() }] : []),
  ...inMenu(all).map(a => ({ id: `image.attribute.${a.id}`, label: `${a.label}...`, run: () => go(a.id) })),
];

/** A menu's entries for images (those not generated yet too: a job's card is an image): Attributes, then the shortcuts. */
export const imageEntries = (images: Card[]): Entry[] => images.length ? entries(known(), attr => open({ attr, images })) : [];

/** The window for jobs known by their ids (the Queue's rows, the live preview): for their images, like any others. */
async function openForJobs(jobs: string[], attr?: string) {
  try {
    const { items } = await ok(client.POST('/api/queue/images', { body: { ids: jobs } }));
    if (items.length) open({ attr, images: items }); else toast('These jobs have made no image or video yet.');
  } catch (e) { toastError(e); }
}
/** A menu's entries for queued jobs: their images'. */
export const jobEntries = (jobs: string[]): Entry[] => entries(known(), attr => void openForJobs(jobs, attr));

/** A queued job's buttons: Attributes, then the shortcuts. */
export function JobButtons({ id }: { id: string }) {
  const all = useAttributes() ?? [];
  return <>{entries(all, attr => void openForJobs([id], attr)).map(e => <Button key={e.label} size="compact-sm" onClick={e.run}>{e.label}</Button>)}</>;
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

/** The cards a value was given to, showing it: as the server will say. */
const KEEP = Symbol('keep');  // the value stays as the card has it: only whose it is changes

function valued(attr: string, given: unknown, which: (c: Card) => boolean, own: boolean): Layer[] {
  const to = (c: Card): Card => {
    if (!which(c)) return c;
    const value = given === KEEP ? c.attrs?.[attr]?.value : given;
    return { ...c, attrs: { ...c.attrs, [attr]: { value, own } },
      ...(attr === 'collection' ? { collection: (value as string | null) || c.collection, own_collection: own } : {}),
      ...(attr === 'tags' ? { tags: (value as string[] | null) ?? [], own_tags: own } : {}) };
  };
  return [
    over<ImagesPage | undefined>(K.images, d => d && (d.items.some(which) ? { ...d, items: d.items.map(to) } : d)),
    over<Card | undefined>(K.image, d => d && to(d)),
  ];
}

/** A value given to these images alone, where it is shown: seen at once, and as it was when it is refused, with the reason. */
export async function giveImages(attr: string, images: Card[], value: unknown): Promise<void> {
  const ids = images.map(i => i.id), mine = new Set(ids);
  try {
    await hopeful(valued(attr, value, c => mine.has(c.id), true), () => ok(client.PUT('/api/attributes/{id}/values', { params: { path: { id: attr } }, body: { images: ids, value } })));
  } catch (e) { toastError(e); }
  await settle(ids);  // a card changed out of the filters stays, dimmed
}

type Valued = { attrs?: Record<string, { value?: unknown; own?: boolean }> };  // a card

/** What some prompts have in common (the server's), as a field starts: the value, or Mixed. */
const fromShared = (a: Attribute, sh: Shared | undefined) => {
  const x = sh?.[a.id];
  if (x?.mixed) return { value: NOTHING(a), mixed: true };
  const v = x?.value;
  return { value: v == null || v === a.options.default ? NOTHING(a) : v, mixed: false };
};

export function EditAttribute() {
  const target = useSession(x => x.edit), all = useAttributes();
  const images = useMemo(() => target?.images ?? [], [target]);
  const soon = images.some(i => i.making);  // not generated yet: nothing of its own over its prompt, so no override is offered
  const attrs = useMemo(() => (all ?? []).filter(a => target?.attr ? a.id === target.attr && a.settable : inWindow([a]).length), [all, target]);
  const prompts = useMemo(() => [...new Set(images.map(i => i.prompt_hash).filter((h): h is string => !!h))], [images]);
  const onPrompt = attrs.some(a => a.on_prompt);
  // the images' prompts' values, as one
  const shared = useQuery({ queryKey: ['shared-attrs', prompts], staleTime: 0, retry: false, enabled: !!target && onPrompt && prompts.length > 0,
    queryFn: () => ok(client.POST('/api/attributes/prompts/values', { body: { ids: prompts } })) });
  const overridden = (a: Attribute) => a.on_prompt && images.some(i => i.attrs?.[a.id]?.own);
  const [changes, setChanges] = useState<Record<string, Change>>({});
  const [override, setOverride] = useState<Record<string, boolean>>({});  // images: the fields showing an override
  useEffect(() => {
    if (!target) return;
    setChanges({});
    setOverride(Object.fromEntries(attrs.filter(a => overridden(a) || (a.on_prompt && !prompts.length)).map(a => [a.id, true])));
  }, [target]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!target || !all || !attrs.length || !images.length) return null;
  const n = images.length, what = images.every(i => i.making) ? 'job' : 'image';
  const sub = plural(n, what);
  const title = target.attr ? attrs[0].label : 'Attributes';
  const waiting = shared.isPending && shared.fetchStatus !== 'idle';
  if (waiting || shared.isError) return <Dialog opened onClose={close} title={title} subtitle={sub} size={560}>
    {shared.isError ? <Notice>{errorText(shared.error)}</Notice> : <Group justify="center" p="lg"><Loader size="sm" /></Group>}
    {shared.isError && <Group justify="flex-end" gap="sm" mt="md"><Button onClick={close}>Close</Button><Button onClick={() => void shared.refetch()}>Try again</Button></Group>}
  </Dialog>;

  const promptWord = prompts.length > 1 ? `${prompts.length} prompts` : 'The prompt';
  const isOverride = (a: Attribute) => !soon && a.on_prompt && !!override[a.id];
  const shown = (a: Attribute) => {
    const ch = changes[a.id];
    if (ch && 'value' in ch) return { value: ch.value, placeholder: undefined };
    const s = a.on_prompt && !isOverride(a) ? fromShared(a, shared.data?.attrs as Shared | undefined)
      : isOverride(a) && !overridden(a) ? fromShared(a, shared.data?.attrs as Shared | undefined)  // a new override starts from the prompt's
        : startOf(a, images);
    return { value: s.value, placeholder: s.mixed ? 'Mixed' : undefined };
  };
  const hint = (a: Attribute) => !a.on_prompt ? hintOf(a) : isOverride(a) ? (n === 1 ? `This ${noun(images)} only` : `These ${noun(images)}s only`) : promptWord;
  const toOverride = (a: Attribute) => { setOverride(o => ({ ...o, [a.id]: true })); setChanges(c => { const x = { ...c }; delete x[a.id]; return x; }); };
  const toPrompt = (a: Attribute) => {
    setOverride(o => ({ ...o, [a.id]: false }));
    setChanges(c => { const x = { ...c }; if (overridden(a)) x[a.id] = { dropOverride: true }; else delete x[a.id]; return x; });
  };
  // Saved: the window closes and the cards show the values at once (api/hopeful.ts), then the values are sent. Refused,
  // the cards are as they were and the reason is said.
  const save = async () => {
    const ids = images.map(i => i.id), mine = new Set(ids), ofPrompts = new Set(prompts);
    const sends: { id: string; to: object }[] = [], layers: Layer[] = [];
    let named = false;  // a value given to the prompts: every image of them changed, not only those picked
    for (const a of attrs) {
      const ch = changes[a.id];
      if (!ch) continue;
      if (ch.dropOverride) {  // the images' own value given up: they show the prompt's (as this window read it; where the prompts differ, each card's own until the answer is in)
        sends.push({ id: a.id, to: { images: ids, inherit: true } });
        const theirs = fromShared(a, shared.data?.attrs as Shared | undefined);
        layers.push(...valued(a.id, theirs.mixed ? KEEP : theirs.value, c => mine.has(c.id), false));
      }  // (what the prompt has is not known here: the cards show it when the answer is in)
      if ('value' in ch) {
        const value = !a.many && isEmpty(ch.value) ? null : typeof ch.value === 'string' ? ch.value.trim() : ch.value;
        const toPrompts = a.on_prompt && !isOverride(a);
        named ||= toPrompts;
        sends.push({ id: a.id, to: { ...(toPrompts ? { prompts } : { images: ids }), value } });
        layers.push(...valued(a.id, value, toPrompts ? c => !!c.prompt_hash && ofPrompts.has(c.prompt_hash) && !c.attrs?.[a.id]?.own : c => mine.has(c.id), !toPrompts));
      }
    }
    close();
    try {
      await hopeful(layers, async () => {
        for (const { id, to } of sends) await ok(client.PUT('/api/attributes/{id}/values', { params: { path: { id } }, body: to }));
      });
      toast('Saved');
    } catch (e) { toastError(e); }
    refresh.queue();
    void queryClient.invalidateQueries({ queryKey: ['shared-attrs'] });
    await settle(ids, named ? prompts : []);  // a card changed out of the filters stays, dimmed
  };
  return <Dialog opened onClose={close} title={title} subtitle={sub} size={560}>
    <FormGrid>
      {attrs.map(a => {
        const { value, placeholder } = shown(a), over = isOverride(a);
        const switcher = soon || !a.on_prompt ? null : over
          ? (prompts.length > 0 && <Button size="compact-sm" onClick={() => toPrompt(a)}>Use prompt value</Button>)
          : <Button size="compact-sm" title={`Set for these ${noun(images)}s only`} onClick={() => toOverride(a)}>Override</Button>;
        return <FormRow key={a.id} label={over ? <Group gap={6} wrap="nowrap">{a.label}<Tag tone="warn">Override</Tag></Group> : a.label} hint={hint(a)} action={switcher || undefined}>
          <Field a={a} value={value} placeholder={placeholder} onChange={v => setChanges(c => ({ ...c, [a.id]: { ...c[a.id], value: v } }))} />
        </FormRow>;
      })}
    </FormGrid>
    <Group justify="flex-end" gap="sm" mt="md">
      <Button onClick={close}>Cancel</Button>
      <Button tone="primary" disabled={!Object.keys(changes).length} onClick={save}>Save</Button>
    </Group>
  </Dialog>;
}
