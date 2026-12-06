// Settings > Image attributes. What there is (root): the modules, each on or off (those the app needs stay on),
// and attributes of one's own on the built-in types. Where each shows (anyone, for themselves): the sidebar and the
// image menu (in an order), the side panel, New task and the canvas.
import { useState } from 'react';
import { Group, Stack, Text } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { client, errorText, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { SettingsPageDef } from '../../app/settingsPages';
import { ask, Button, Check, Dropdown, FormRow, FormSection, Hint, IconButton, NumberField, Table, Tag, TagsField, TextField, toast, Toggle } from '../../ui';
import { AXES } from '../../lib/compare';
import { useAccess } from '../access/AccessGate';
import { loadAll, type Attribute } from './api';

const useAll = () => useQuery({ queryKey: ['attributes'], queryFn: loadAll, staleTime: Infinity }).data;
const changed = () => { for (const k of ['attributes', 'facets', 'images', 'facet']) queryClient.invalidateQueries({ queryKey: [k] }); };
const fail = (e: unknown) => toast(errorText(e));

const TYPE_LABELS: Record<string, string> = { text: 'Text', path: 'Folder path', labels: 'Labels (several)', choice: 'Choice', number: 'Number', rating: 'Rating', flag: 'Yes or no' };

function Modules() {
  const all = useAll();
  if (!all) return null;
  const names = new Map(all.attributes.map(a => [a.id, a.label]));
  const turn = async (id: string, enabled: boolean) => {
    try { await ok(client.PUT('/api/attributes/modules/{id}', { params: { path: { id } }, body: { enabled } })); changed(); } catch (e) { fail(e); }
  };
  const remove = async (id: string, label: string) => {
    if (!await ask({ title: `Remove ${label}?`, message: `${label} and its attributes leave the app. Values already given to them stay, and come back if it is installed again.`, action: 'Remove', danger: true })) return;
    try { await ok(client.DELETE('/api/attributes/modules/{id}', { params: { path: { id } } })); changed(); } catch (e) { fail(e); }
  };
  return <FormSection title="Modules"><FormRow full><Stack gap="sm"><Table>
    <thead><tr><th>Module</th><th>Attributes</th><th>On</th><th></th></tr></thead>
    <tbody>{all.modules.map(m => <tr key={m.id}>
      <td>{m.label}{m.builtin && <Tag>built in</Tag>}{m.installed && <Tag title="Installed: its code runs in the app">{m.version ? `v${m.version}` : 'installed'}</Tag>}</td>
      <td><Text size="sm" c="dimmed">{m.attributes.map(id => names.get(id) ?? id).join(', ') || 'none'}</Text></td>
      <td>{m.required ? <Text size="sm" c="dimmed" title="The app needs it">always</Text> : <Toggle label={`Use ${m.label}`} checked={m.enabled} onChange={v => turn(m.id, v)} />}</td>
      <td>{m.installed && <Button size="compact-xs" tone="danger" onClick={() => remove(m.id, m.label)}>Remove</Button>}</td>
    </tr>)}</tbody>
  </Table><Install /></Stack></FormRow></FormSection>;
}

/** A module from its .zip: a file, or a link. Its code runs in the app, so root is asked first. */
function Install() {
  const [url, setUrl] = useState(''), [busy, setBusy] = useState(false);
  const sure = () => ask({ title: 'Install a module?', action: 'Install',
    message: 'A module runs its own code in ComfyShelf, on the server and in the page. Install only modules from people you trust.' });
  const done = (id: string) => { changed(); toast(`${id} installed`); };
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
        done(j.id);
      } catch (e) { fail(e); } finally { setBusy(false); }
    };
    input.click();
  };
  const link = async () => {
    if (!await sure()) return;
    setBusy(true);
    try { done((await ok(client.POST('/api/attributes/modules/fetch', { body: { url: url.trim() } }))).id); setUrl(''); } catch (e) { fail(e); } finally { setBusy(false); }
  };
  return <Group gap="sm" align="flex-start">
    <Button onClick={file} loading={busy}>Install from a file...</Button>
    <TextField w={320} placeholder="https://.../module.zip" value={url} onChange={setUrl} aria-label="Module link" />
    <Button disabled={!url.trim().startsWith('https://')} loading={busy} onClick={link}>Install from the link</Button>
  </Group>;
}

function Define({ types }: { types: string[] }) {
  const [label, setLabel] = useState(''), [type, setType] = useState('text'), [onPrompt, setOnPrompt] = useState(false);
  const [choices, setChoices] = useState<string[]>([]), [min, setMin] = useState<number | ''>(1), [max, setMax] = useState<number | ''>(5), [err, setErr] = useState('');
  const add = async () => {
    setErr('');
    try {
      await ok(client.POST('/api/attributes', { body: { label, type, on_prompt: onPrompt, choices, min: min === '' ? null : min, max: max === '' ? null : max } }));
      setLabel(''); setChoices([]); changed(); toast(`${label.trim()} added`);
    } catch (e) { setErr(errorText(e)); }
  };
  return <>
    <FormRow label="Name"><TextField w={240} value={label} onChange={setLabel} aria-label="New attribute's name" error={err || undefined} /></FormRow>
    <FormRow label="Type"><Dropdown w={240} aria-label="New attribute's type" value={type} onChange={v => v && setType(v)} data={types.map(t => ({ value: t, label: TYPE_LABELS[t] ?? t }))} /></FormRow>
    {type === 'choice' && <FormRow label="Choices"><TagsField w={360} value={choices} onChange={setChoices} aria-label="Choices" placeholder="Type one, then Enter" /></FormRow>}
    {type === 'rating' && <FormRow label="From, to"><Group gap="xs">
      <NumberField w={90} kind="int" value={min} onChange={v => setMin(typeof v === 'number' ? v : '')} aria-label="Lowest" />
      <NumberField w={90} kind="int" value={max} onChange={v => setMax(typeof v === 'number' ? v : '')} aria-label="Highest" />
    </Group></FormRow>}
    <FormRow label="On the prompt" hint="Every image of a prompt has it, unless the image has its own">
      <Check aria-label="Set on the prompt" checked={onPrompt} onChange={setOnPrompt} /></FormRow>
    <FormRow label=""><Group><Button tone="primary" disabled={!label.trim() || (type === 'choice' && !choices.length)} onClick={add}>Add attribute</Button></Group></FormRow>
  </>;
}

function Mine() {
  const all = useAll();
  if (!all) return null;
  const mine = all.attributes.filter(a => a.custom);
  const drop = async (a: Attribute) => {
    if (!await ask({ title: `Delete ${a.label}?`, message: `Every value given to ${a.label} is deleted too, in every space.`, action: 'Delete', danger: true })) return;
    try { await ok(client.DELETE('/api/attributes/{id}', { params: { path: { id: a.id } } })); changed(); } catch (e) { fail(e); }
  };
  return <FormSection title="Your attributes">
    {mine.length > 0 && <FormRow full><Table>
      <thead><tr><th>Name</th><th>Type</th><th></th></tr></thead>
      <tbody>{mine.map(a => <tr key={a.id}>
        <td>{a.label}{a.on_prompt && <Tag title="Every image of a prompt has it, unless the image has its own">on the prompt</Tag>}</td>
        <td>{TYPE_LABELS[a.type] ?? a.type}{a.type === 'choice' && <Text span size="sm" c="dimmed"> · {Object.keys(a.options.choices ?? {}).join(', ')}</Text>}</td>
        <td><Button size="compact-xs" tone="danger" onClick={() => drop(a)}>Delete</Button></td>
      </tr>)}</tbody>
    </Table></FormRow>}
    <Define types={all.definable} />
  </FormSection>;
}

type Show = Attribute['show'];
const save = async (a: Attribute, show: Show) => {
  try { await ok(client.PUT('/api/attributes/{id}/show', { params: { path: { id: a.id } }, body: show })); changed(); } catch (e) { fail(e); }
};

/** On or off in a list kept in order (the sidebar, the menu): on goes last; up and down swap with the neighbour. */
function Ordered({ a, list, where, label }: { a: Attribute; list: Attribute[]; where: 'sidebar' | 'menu'; label: string }) {
  const on = a.show[where] != null, at = list.findIndex(x => x.id === a.id);
  const swap = async (by: -1 | 1) => {
    const b = list[at + by];
    if (!b) return;
    await save(a, { ...a.show, [where]: b.show[where] }); await save(b, { ...b.show, [where]: a.show[where] });
  };
  const last = Math.max(0, ...list.map(x => x.show[where] ?? 0));
  return <Group gap={2} wrap="nowrap">
    <Check aria-label={`${a.label} ${label}`} checked={on} onChange={v => save(a, { ...a.show, [where]: v ? last + 10 : null })} />
    {on && <><IconButton icon="prev" size="sm" label={`${a.label} earlier ${label}`} tip="Earlier" disabled={at <= 0} onClick={() => swap(-1)} style={{ rotate: '90deg' }} />
      <IconButton icon="next" size="sm" label={`${a.label} later ${label}`} tip="Later" disabled={at >= list.length - 1} onClick={() => swap(1)} style={{ rotate: '90deg' }} /></>}
  </Group>;
}

function Shown() {
  const all = useAll();
  if (!all) return null;
  const attrs = all.attributes;
  const order = (where: 'sidebar' | 'menu') => attrs.filter(a => a.show[where] != null).sort((a, b) => a.show[where]! - b.show[where]!);
  const side = order('sidebar'), menu = order('menu');
  const rows = [...attrs].sort((a, b) => (a.show.sidebar ?? 1e9) - (b.show.sidebar ?? 1e9));
  return <FormSection title="Where each shows"><FormRow full><Stack gap="sm">
    <Hint>Your own choice: other users choose theirs</Hint>
    <Table>
      <thead><tr><th>Attribute</th><th>Sidebar</th><th>Image menu</th><th>Side panel</th><th>New task, canvas</th><th>Compare, group</th></tr></thead>
      <tbody>{rows.map(a => <tr key={a.id}>
        <td>{a.label}{a.origin === 'generation' && <Tag title="Read from the image's file">from the file</Tag>}</td>
        <td>{a.filter ? <Ordered a={a} list={side} where="sidebar" label="in the sidebar" /> : null}</td>
        <td>{a.settable ? <Ordered a={a} list={menu} where="menu" label="in the image menu" /> : null}</td>
        <td>{a.settable ? <Check aria-label={`${a.label} in the side panel`} checked={a.show.panel} onChange={v => save(a, { ...a.show, panel: v })} /> : null}</td>
        <td>{a.settable ? <Check aria-label={`${a.label} at creation`} checked={a.show.create} onChange={v => save(a, { ...a.show, create: v })} /> : null}</td>
        <td>{a.settable || AXES.some(([v]) => v === a.id) ? <Check aria-label={`${a.label} to compare and group by`} checked={a.show.axis} onChange={v => save(a, { ...a.show, axis: v })} /> : null}</td>
      </tr>)}</tbody>
    </Table>
  </Stack></FormRow></FormSection>;
}

function AttributesPage() {
  const root = useAccess().data?.user?.role === 'root';
  return <>{root && <><Modules /><Mine /></>}<Shown /></>;
}

export const settingsPages: SettingsPageDef[] = [
  { key: 'attributes', label: 'Image attributes', icon: 'filter', order: 2, View: AttributesPage },
];
