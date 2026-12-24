// Settings > Attributes. What there is (root): the modules, each on or off (those the app needs stay on), and in
// each, single attributes on or off for everyone; attributes of one's own on the built-in types. Where each shows
// (anyone, for themselves): the gallery's filters, the image menu, New task and the canvas, the Matrix and groups,
// cards; and their order, the same wherever attributes are listed.
import { hopeful, over, type Layer } from '../../api/hopeful';
import { useState } from 'react';
import { Group, Stack, Text } from '../../ui';
import { useQuery } from '@tanstack/react-query';
import { client, errorText, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { SettingsPageDef } from '../../app/settingsPages';
import { ask, Button, Check, Dropdown, FormRow, FormSection, Hint, InlineEdit, NumberField, SortHandle, Table, Tag, TagsField, TextField, Tip, toast, Toggle, useSortable } from '../../ui';
import s from './settings.module.css';
import { AXES } from '../../lib/compare';
import { useAccess } from '../access/AccessGate';
import { loadAll, type Attribute } from './api';

const useAll = () => useQuery({ queryKey: ['attributes'], queryFn: loadAll, staleTime: Infinity }).data;
const changed = () => { for (const k of ['attributes', 'facets', 'images', 'facet']) queryClient.invalidateQueries({ queryKey: [k] }); };
const fail = (e: unknown) => toast(errorText(e));

type All = NonNullable<ReturnType<typeof useAll>>;
/** A change to what Settings lists of the attributes, as a layer for hopeful(). */
const inAll = (change: (d: All) => All): Layer[] => [over<All | undefined>('attributes', d => d && change(d))];
const typeLabel = (all: All, id: string) => all.types.find(t => t.id === id)?.label ?? id;
const settingsOf = (all: All, id: string) => all.types.find(t => t.id === id)?.needs ?? [];

function Modules() {
  const all = useAll();
  if (!all) return null;
  // shown at once (api/hopeful.ts): refused, the switch is back and the reason is said
  const turnOne = async (id: string, enabled: boolean) => {
    try { await hopeful(inAll(d => ({ ...d, modules: d.modules.map(m => ({ ...m, attributes: m.attributes.map(a => a.id === id ? { ...a, enabled } : a) })) })),
      () => ok(client.PUT('/api/attributes/{id}/enabled', { params: { path: { id } }, body: { enabled } }))); } catch (e) { fail(e); }
    changed();
  };
  const turn = async (id: string, enabled: boolean) => {
    try { await hopeful(inAll(d => ({ ...d, modules: d.modules.map(m => m.id === id ? { ...m, enabled } : m) })),
      () => ok(client.PUT('/api/attributes/modules/{id}', { params: { path: { id } }, body: { enabled } }))); } catch (e) { fail(e); }
    changed();
  };
  const remove = async (id: string, label: string) => {
    if (!await ask({ title: `Remove ${label}?`, action: 'Remove', danger: true,
      message: `Removing ${label} removes its attributes from the app. The values given to those attributes are kept, and come back if ${label} is installed again.` })) return;
    try { await ok(client.DELETE('/api/attributes/modules/{id}', { params: { path: { id } } })); changed(); } catch (e) { fail(e); }
  };
  return <FormSection title="Modules"><FormRow full><Stack gap="sm"><Table>
    <thead><tr><th>Module</th><th>Attributes</th><th>On</th><th></th></tr></thead>
    <tbody>{all.modules.map(m => <tr key={m.id}>
      <td>{m.label}{m.builtin && <Tag>built in</Tag>}{m.installed && <Tag title="Installed module">{m.version ? `v${m.version}` : 'installed'}</Tag>}</td>
      <td>{m.attributes.length ? <Group gap="sm">{m.attributes.map(a => <Check key={a.id} size="xs" label={a.label} aria-label={`Use ${a.label}`}
        title={a.required ? 'Required' : undefined} checked={a.enabled} disabled={a.required || !m.enabled} onChange={v => turnOne(a.id, v)} />)}</Group>
        : <Text size="sm" c="dimmed">none</Text>}</td>
      <td>{m.required ? <Text size="sm" c="dimmed" title="Required">always</Text> : <Toggle label={`Use ${m.label}`} checked={m.enabled} onChange={v => turn(m.id, v)} />}</td>
      <td>{m.installed && <Button size="compact-xs" tone="danger" onClick={() => remove(m.id, m.label)}>Remove</Button>}</td>
    </tr>)}</tbody>
  </Table><Install /></Stack></FormRow></FormSection>;
}

/** A module from its .zip: a file, or a link. Its code runs in the app, so root is asked first. */
function Install() {
  const [url, setUrl] = useState(''), [busy, setBusy] = useState(false);
  const sure = () => ask({ title: 'Install a module?', action: 'Install',
    message: 'A module runs its own code in ComfyShelf, on the server and in the page. Install only modules from people you trust.' });
  const done = async (id: string) => {
    await queryClient.invalidateQueries({ queryKey: ['attributes'] });
    const all = queryClient.getQueryData<All>(['attributes']);
    toast(`${all?.modules.find(m => m.id === id)?.label ?? id} installed`); changed();
  };
  const file = () => {
    const input = document.createElement('input');
    input.type = 'file'; input.accept = '.zip,application/zip';
    input.onchange = async () => {
      const f = input.files?.[0];
      if (!f || !await sure()) return;
      setBusy(true);
      try {
        const r = await fetch('/api/attributes/modules/install', { method: 'POST', body: f, headers: { 'content-type': 'application/zip' } });
        const j = await r.json();
        if (!r.ok) throw new Error(j.detail ?? `${r.status}`);
        await done(j.id);
      } catch (e) { fail(e); } finally { setBusy(false); }
    };
    input.click();
  };
  const link = async () => {
    if (!await sure()) return;
    setBusy(true);
    try { await done((await ok(client.POST('/api/attributes/modules/fetch', { body: { url: url.trim() } }))).id); setUrl(''); } catch (e) { fail(e); } finally { setBusy(false); }
  };
  return <Group gap="sm" align="flex-start">
    <Button onClick={file} loading={busy}>Install from a file...</Button>
    <TextField w={320} placeholder="https://.../module.zip" value={url} onChange={setUrl} aria-label="Module link" />
    <Button disabled={!url.trim().startsWith('https://')} loading={busy} onClick={link}>Install from the link</Button>
  </Group>;
}

function Define({ all }: { all: All }) {
  const [label, setLabel] = useState(''), [type, setType] = useState('text'), [onPrompt, setOnPrompt] = useState(false);
  const [choices, setChoices] = useState<string[]>([]), [min, setMin] = useState<number | ''>(''), [max, setMax] = useState<number | ''>(''), [err, setErr] = useState('');
  const add = async () => {
    setErr('');
    try {
      await ok(client.POST('/api/attributes', { body: { label, type, on_prompt: onPrompt, choices, min: min === '' ? null : min, max: max === '' ? null : max } }));
      setLabel(''); setChoices([]); changed(); toast(`${label.trim()} added`);
    } catch (e) { setErr(errorText(e)); }
  };
  return <>
    <FormRow label="Name"><TextField w={240} value={label} onChange={setLabel} aria-label="New attribute's name" error={err || undefined} /></FormRow>
    <FormRow label="Type"><Dropdown w={240} aria-label="New attribute's type" value={type} onChange={v => v && setType(v)} data={all.definable.map(t => ({ value: t, label: typeLabel(all, t) }))} /></FormRow>
    {settingsOf(all, type).includes('choices') && <FormRow label="Choices"><TagsField w={360} value={choices} onChange={setChoices} aria-label="Choices" placeholder="Type one, then Enter" /></FormRow>}
    {(all.types.find(t => t.id === type)?.value === 'number') && <FormRow label="From, to"><Group gap="xs">
      <NumberField w={90} kind={type === 'rating' ? 'int' : 'float'} value={min} onChange={v => setMin(typeof v === 'number' ? v : '')} aria-label="Lowest" />
      <NumberField w={90} kind={type === 'rating' ? 'int' : 'float'} value={max} onChange={v => setMax(typeof v === 'number' ? v : '')} aria-label="Highest" />
    </Group></FormRow>}
    <FormRow label="Set per prompt">
      <Check aria-label="Set on the prompt" checked={onPrompt} onChange={setOnPrompt} /></FormRow>
    <FormRow label=""><Group><Button tone="primary" disabled={!label.trim() || (type === 'choice' && !choices.length)} onClick={add}>Add attribute</Button></Group></FormRow>
  </>;
}

function Mine() {
  const all = useAll();
  if (!all) return null;
  const mine = all.attributes.filter(a => a.custom);
  const drop = async (a: Attribute) => {
    if (!await ask({ title: `Delete ${a.label}?`, message: `Deleting ${a.label} also deletes every value given to ${a.label}, in every space.`, action: 'Delete', danger: true })) return;
    try { await ok(client.DELETE('/api/attributes/{id}', { params: { path: { id: a.id } } })); changed(); } catch (e) { fail(e); }
  };
  const change = async (a: Attribute, body: { label?: string; on_prompt?: boolean; choices?: string[] }) => {
    try { await ok(client.PATCH('/api/attributes/{id}', { params: { path: { id: a.id } }, body })); changed(); } catch (e) { fail(e); }
  };
  return <FormSection title="Your attributes">
    {mine.length > 0 && <FormRow full><div className={s.mine}>{mine.map(a => <div key={a.id} className={s.box}>
      <span className={s.k}>Name</span>
      <InlineEdit value={a.label} save={v => change(a, { label: v })} named={`${a.label}: name`} maxLength={40} />
      <span className={s.k}>{typeLabel(all, a.type)}</span>
      {settingsOf(all, a.type).includes('choices')
        ? <TagsField size="xs" value={Object.keys(a.options.choices ?? {})} onChange={v => v.length && change(a, { choices: v })} aria-label={`${a.label}: choices`} />
        : <Text size="sm" c="dimmed">{a.options.min != null || a.options.max != null ? `${a.options.min ?? ''} to ${a.options.max ?? ''}` : 'Any value'}</Text>}
      <span className={s.k}>Set per prompt</span>
      <Check aria-label={`${a.label}: on the prompt`} checked={a.on_prompt} onChange={v => change(a, { on_prompt: v })} />
      <div className={s.end}><Button size="compact-xs" tone="danger" onClick={() => drop(a)}>Delete</Button></div>
    </div>)}</div></FormRow>}
    <Define all={all} />
  </FormSection>;
}

type Show = Attribute['show'];
const save = async (a: Attribute, show: Show) => {
  // shown at once: a second tick in the same row starts from this one, not from what the server last said
  try { await hopeful(inAll(d => ({ ...d, attributes: d.attributes.map(x => x.id === a.id ? { ...x, show } : x) })),
    () => ok(client.PUT('/api/attributes/{id}/show', { params: { path: { id: a.id } }, body: show }))); } catch (e) { fail(e); }
  changed();
};

// each place attributes can show, and what it means
const PLACES = [
  ['sidebar', 'Gallery filters', 'A filter beside the gallery'],
  ['menu', 'Menu entry', 'An entry in the menu of an image or video'],
  ['create', 'New task, canvas', 'A field in New task and on the canvas'],
  ['axis', 'Matrix, group', 'A Matrix row or column, and a grouping field'],
  ['card', 'Cards', 'Shown on the gallery\'s cards'],
] as const;
type Place = typeof PLACES[number][0];

/** Whether an attribute can show in a place at all. Everything that can, is a choice. What cannot: a filter needs a
 * way to narrow by it, a menu entry and New task give a value (so only what people give, and before there is an
 * image only what is given to a prompt), and a card or the Matrix needs a value it can read off the image. */
const can = (a: Attribute, where: Place) => where === 'sidebar' ? a.filter : where === 'menu' ? a.settable : where === 'create' ? a.settable && a.on_prompt
  : a.settable || a.valued || a.id === 'stars' || AXES.some(([v]) => v === a.id);
const isOn = (a: Attribute, where: Place) => where === 'sidebar' || where === 'menu' ? a.show[where] != null : a.show[where];

function Shown() {
  const all = useAll();
  const rows = (all?.attributes ?? []).filter(a => !a.fixed);  // those the app places itself are not arranged here
  const sort = useSortable(rows.map(a => a.id), async ids => {
    try { await ok(client.PUT('/api/attributes/order', { body: { ids } })); changed(); } catch (e) { fail(e); throw e; }
  });
  if (!all) return null;
  const set = (a: Attribute, where: Place, on: boolean) => save(a, { ...a.show, [where]: where === 'sidebar' || where === 'menu' ? (on ? a.show.order : null) : on });
  return <FormSection title="Where each shows"><FormRow full><Stack gap="sm">
    <Hint>These choices apply to your account only. Drag a row to reorder.</Hint>
    <Table>
      <thead><tr><th /><th>Attribute</th>{PLACES.map(([id, label, tip]) => <th key={id}><Tip label={tip}><span className={s.place}>{label}</span></Tip></th>)}</tr></thead>
      <tbody>{sort.ids.map(id => rows.find(a => a.id === id)).filter((a): a is Attribute => !!a).map(a => <tr key={a.id} {...sort.row(a.id)}>
        <td className={s.grip}><SortHandle {...sort.handle(a.id, `Move ${a.label}`)} /></td>
        <td>{a.label}{a.origin === 'generation' && <Tag title="From the file">from the file</Tag>}</td>
        {PLACES.map(([id, label]) => <td key={id}>{can(a, id) && <Check aria-label={`${a.label}: ${label}`} checked={isOn(a, id)} onChange={v => set(a, id, v)} />}</td>)}
      </tr>)}</tbody>
    </Table>
  </Stack></FormRow></FormSection>;
}

function AttributesPage() {
  const root = useAccess().data?.user?.role === 'root';
  return <>{root && <><Modules /><Mine /></>}<Shown /></>;
}

export const settingsPages: SettingsPageDef[] = [
  { key: 'attributes', label: 'Attributes', icon: 'filter', order: 2, View: AttributesPage },
];
