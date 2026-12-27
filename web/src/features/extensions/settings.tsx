// Settings > Extensions (root): what adds to ComfyShelf, each on or off, and installing more from a .zip or a link.
import { useState } from 'react';
import { client, errorText, ok } from '../../api/client';
import { hopeful, over } from '../../api/hopeful';
import type { SettingsPageDef } from '../../app/settingsPages';
import { extensionsChanged, useExtensions, type Extension } from '../../extension/run';
import { Needs, useNeeds } from '../needs/Needs';
import { ask, Button, FormRow, FormSection, Group, Loader, Stack, Table, Tag, Text, TextField, toast, toastError, Toggle } from '../../ui';

/** What it needs and does not have: what that is for, and how to get it. */
function NeedsLine({ name, label, optional }: { name: string; label: string; optional?: boolean }) {
  const { missing } = useNeeds(name);
  return missing.length ? <Group gap="xs" mt={4}><Text size="sm" c="dimmed">{label}{optional ? ' (optional)' : ''}</Text><Needs of={name} size="compact-xs" /></Group> : null;
}

/** Extensions by their names, as a sentence lists them: "3D models", "Movies and 3D models". */
const names = (all: Extension[], ids: string[]) => { const n = ids.map(id => all.find(x => x.id === id)?.label ?? id); return n.length > 1 ? `${n.slice(0, -1).join(', ')} and ${n[n.length - 1]}` : n[0]; };

function List({ all }: { all: Extension[] }) {
  // shown at once (api/hopeful.ts): refused, the switch is back and the reason is said
  const turn = async (e: Extension, enabled: boolean) => {
    // those that cannot work without it stop with it: said before, since nothing else on the page would say why
    const stop = enabled ? [] : all.filter(x => x.enabled && !x.error && x.requires?.includes(e.id)).map(x => x.label);
    if (stop.length && !await ask({ title: `Switch ${e.label} off?`, action: 'Switch off',
      message: `${stop.join(' and ')} cannot work without ${e.label}. Switching ${e.label} off stops ${stop.length > 1 ? 'them' : stop[0]} too, until ${e.label} is switched on again.` })) return;
    try {
      const now = await hopeful([over<Extension[] | undefined>('extensions', d => d?.map(x => x.id === e.id ? { ...x, enabled } : x))],
        () => ok(client.PUT('/api/extensions/{id}', { params: { path: { id: e.id } }, body: { enabled } })));
      await extensionsChanged(now);
    } catch (x) { toastError(x); }
  };
  const again = async (e: Extension) => {
    try {
      await hopeful([over<Extension[] | undefined>('extensions', d => d?.map(x => x.id === e.id ? { ...x, containers: 'starting', containers_error: null } : x))],
        () => ok(client.POST('/api/extensions/{id}/containers', { params: { path: { id: e.id } } })));
    } catch (x) { toastError(x); }
  };
  const remove = async (e: Extension) => {
    if (!await ask({ title: `Remove ${e.label}?`, action: 'Remove', danger: true,
      message: `Removing ${e.label} takes everything it adds out of ComfyShelf. What it saved is kept, and is there again if ${e.label} is installed again.` })) return;
    try { await ok(client.DELETE('/api/extensions/{id}', { params: { path: { id: e.id } } })); await extensionsChanged(); } catch (x) { toastError(x); }
  };
  return <Table>
    <thead><tr><th>Extension</th><th>On</th><th></th></tr></thead>
    <tbody>{all.map(e => <tr key={e.id}>
      <td><Group gap="xs"><Text size="sm" fw={600}>{e.label}</Text>{e.version && <Text size="xs" c="dimmed">{e.version}</Text>}{!e.shipped && <Tag>installed</Tag>}</Group>
        {e.description && <Text size="sm" c="dimmed">{e.description}</Text>}
        {!!e.requires?.length && <Text size="sm" c="dimmed">Needs {names(all, e.requires)}.</Text>}
        {!!e.uses?.some(id => all.some(x => x.id === id)) && <Text size="sm" c="dimmed">Does more with {names(all, e.uses.filter(id => all.some(x => x.id === id)))}.</Text>}
        {e.enabled && e.needs?.map(n => <NeedsLine key={n.name} name={n.name} label={n.label} optional={n.optional} />)}
        {e.enabled && e.containers === 'starting' && <Group gap="xs" mt={4}><Loader size={14} /><Text size="sm" c="dimmed">Setting up its containers. This can take a few minutes.</Text></Group>}
        {e.enabled && e.containers === 'failed' && <Group gap="xs" mt={4}><Text size="sm" c="red">{e.containers_error}</Text><Button size="compact-xs" onClick={() => again(e)}>Try again</Button></Group>}
        {e.enabled && e.error && <Text size="sm" c="red">This extension does not run. {e.error}</Text>}</td>
      <td><Toggle label={`Use ${e.label}`} checked={e.enabled} onChange={v => turn(e, v)} /></td>
      <td>{!e.shipped && <Button size="compact-xs" tone="danger" onClick={() => remove(e)}>Remove</Button>}</td>
    </tr>)}</tbody>
  </Table>;
}

/** An extension from its .zip: a file, or a link. Its code runs in the app, so root is asked first. */
function Install() {
  const [url, setUrl] = useState(''), [busy, setBusy] = useState(false);
  const sure = () => ask({ title: 'Install an extension?', action: 'Install',
    message: 'An extension runs its own code in ComfyShelf, on the server and in the page. It can read the files of every user. Some extensions also run containers of their own beside ComfyShelf. Install only extensions from people you trust.' });
  const doing = async (get: () => Promise<{ id: string }>) => {
    if (!await sure()) return;
    setBusy(true);
    try { await get(); toast('The extension is installed.'); setUrl(''); } catch (e) { toast(errorText(e)); } finally { setBusy(false); void extensionsChanged(); }
  };
  const file = () => {
    const input = document.createElement('input');
    input.type = 'file'; input.accept = '.zip,application/zip';
    input.onchange = () => {
      const f = input.files?.[0];
      if (f) void doing(async () => {
        const r = await fetch('/api/extensions/install', { method: 'POST', body: f, headers: { 'content-type': 'application/zip' } }), j = await r.json();
        if (!r.ok) throw new Error(j.detail ?? `${r.status}`);
        return j;
      });
    };
    input.click();
  };
  return <Group gap="sm" align="flex-start">
    <Button onClick={file} loading={busy}>Install from a file...</Button>
    <TextField w={320} placeholder="https://.../extension.zip" value={url} onChange={setUrl} aria-label="Extension link" />
    <Button disabled={!url.trim().startsWith('https://')} loading={busy} onClick={() => doing(() => ok(client.POST('/api/extensions/fetch', { body: { url: url.trim() } })))}>Install from the link</Button>
  </Group>;
}

function ExtensionsPage() {
  const all = useExtensions();
  return <>
    <FormSection title="Installed"><FormRow full><Stack gap="sm">{all && <List all={all} />}</Stack></FormRow></FormSection>
    <FormSection title="Add"><FormRow full><Install /></FormRow></FormSection>
  </>;
}

export const settingsPages: SettingsPageDef[] = [{ key: 'extensions', label: 'Extensions', icon: 'extension', order: 95, View: ExtensionsPage, rootOnly: true }];
