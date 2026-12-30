// Settings > Access: your password, how far the page reaches (root), the guest (root), signing out.
// Settings > Users (root): the people who may sign in and the shared spaces they may use.
import { hopeful } from '../../api/hopeful';
import { prefSet } from '../../api/prefs';
import { useState } from 'react';
import { Group, Stack, Text } from '../../ui';
import { useQuery } from '@tanstack/react-query';
import { client, errorText, ok } from '../../api/client';
import { SAFETY, queryClient, useBuild, usePrefs } from '../../api/queries';
import { onEvent } from '../../lib/events';
import type { SettingsPageDef } from '../../app/settingsPages';
import { ask, Button, Code, Dropdown, FormRow, FormSection, Hint, NumberField, Secret, Table, Tag, TextField, toast, Toggle } from '../../ui';
import { useAccess } from './AccessGate';

const refresh = () => { for (const k of ['access', 'reach', 'tailscale', 'build', 'users', 'profiles', 'prefs']) queryClient.invalidateQueries({ queryKey: [k] }); };
const LEVELS = [{ value: 'local', label: 'This machine only' }, { value: 'lan', label: 'The local network' }, { value: 'everywhere', label: 'Everywhere' }];

function Password({ has, root }: { has: boolean; root: boolean }) {
  const [current, setCurrent] = useState(''), [pw, setPw] = useState(''), [repeat, setRepeat] = useState(''), [err, setErr] = useState('');
  const save = async (password: string | null) => {
    setErr('');
    try {
      await ok(client.PUT('/api/access/password', { body: { password, current: has ? current : null } }));
      toast(password ? 'Password saved' : 'Password removed');
      setCurrent(''); setPw(''); setRepeat(''); refresh();
    } catch (e) { setErr(errorText(e)); }
  };
  return <FormSection title={root ? 'Root Login' : 'Your Login'} labelWidth={200}>
    {has && <FormRow label="Current"><TextField type="password" value={current} onChange={setCurrent} aria-label="Current password" autoComplete="current-password" /></FormRow>}
    <FormRow label={has ? 'New' : 'Password'}>
      <TextField type="password" value={pw} onChange={setPw} aria-label="New password" autoComplete="new-password" /></FormRow>
    <FormRow label="Again"><TextField type="password" value={repeat} onChange={setRepeat} aria-label="New password again" autoComplete="new-password" error={repeat && repeat !== pw ? 'The passwords do not match.' : undefined} /></FormRow>
    <FormRow label="">
      <Group gap="sm">
        <Button tone="primary" disabled={!pw || pw !== repeat || (has && !current)} onClick={() => save(pw)}>{has ? 'Change' : 'Set'}</Button>
        {has && root && <Button tone="danger" disabled={!current} onClick={() => save(null)}>Remove</Button>}
        {err && <Hint tone="error">{err}</Hint>}
      </Group>
    </FormRow>
  </FormSection>;
}

// What can change outside ComfyShelf (a tunnel started in a terminal, Tailscale's sign-in finished in another tab) is
// read again when you come back to this tab; what the builder changes, when it says so (build.changed).
const OUTSIDE = { refetchOnWindowFocus: true, refetchInterval: SAFETY } as const;
onEvent(['build.changed', 'engine.back'], () => { for (const k of ['reach', 'tailscale']) void queryClient.invalidateQueries({ queryKey: [k] }); });

/** How far the page reaches (root): this machine, the local network, everywhere; and the guest, when everywhere. */
function Reach({ has }: { has: boolean }) {
  const { data, error } = useQuery({ queryKey: ['reach'], queryFn: () => ok(client.GET('/api/access/reach')), staleTime: 0, ...OUTSIDE });  // a tunnel started meanwhile shows
  const { data: build } = useBuild();
  const { data: ts } = useQuery({ queryKey: ['tailscale'], queryFn: () => ok(client.GET('/api/access/tailscale')), staleTime: 0, ...OUTSIDE });
  const prefs = usePrefs();
  const busy = !!build?.running && build.task === 'remote';
  // the menu shows the new choice at once, with a spinner until it is applied (the page's server restarts with it);
  // not applied (no password, not confirmed, refused): back to what it was
  const set = async (level: string) => {
    if (level !== 'local' && !has) { toast('Set a password for root first.'); throw new Error('no password'); }
    if (level === 'everywhere' && !await ask({ title: 'Open ComfyShelf to everywhere?', action: 'Open',
      message: 'Anyone who can reach this address can try to sign in.' })) throw new Error('not confirmed');
    try { await ok(client.PUT('/api/access/reach', { body: { level } })); } catch (e) { toast(errorText(e)); throw e; }
    await Promise.all(['reach', 'build'].map(k => queryClient.refetchQueries({ queryKey: [k] })));
  };
  const pref = (key: string) => prefs.data?.find(p => p.key === key);
  const put = async (key: string, value: unknown) => { try { await hopeful(prefSet(key, value), () => ok(client.PUT('/api/prefs', { body: { key, value } }))); } catch (e) { toast(errorText(e)); } refresh(); };
  const guestOn = !!pref('access.guest.on')?.value;
  return <>
    <FormSection title="Where from" labelWidth={200}>
      <FormRow label="Reach" tip={pref('access.where.level')?.tip} hint={busy ? 'Applying...' : error ? errorText(error) : ts && ts.state !== 'off' && ts.state !== 'unavailable' ? 'Tailscale devices: always' : undefined}>
        <Dropdown w={220} value={data?.level || 'local'} onChange={set} data={LEVELS} disabled={!data} busy={busy} aria-label="Reach" /></FormRow>
      {data?.level !== 'local' && data?.address && <FormRow label="On your network"><Code>{data.address}</Code></FormRow>}
      {data?.level === 'everywhere' && <FormRow label="From outside">
        {data.public ? <Code>{data.public}</Code> : <Hint>No tunnel is running. Start a tunnel with <Code>ngrok http {data.port}</Code>, or forward port {data.port} on your router.</Hint>}
      </FormRow>}
      {!has && <FormRow label=""><Hint>Set a password for root before allowing other devices.</Hint></FormRow>}
    </FormSection>
    {data?.level === 'everywhere' && <FormSection title="Guest" labelWidth={200}>
      <FormRow label="Guest access" tip={pref('access.guest.on')?.tip} hint="No password needed">
        <Toggle checked={guestOn} label="Guest access" onChange={v => put('access.guest.on', v)} /></FormRow>
      {guestOn && <>
        <FormRow label="Jobs waiting at once" tip={pref('access.guest.max_waiting')?.tip}><NumberField w={100} value={Number(pref('access.guest.max_waiting')?.value ?? 3)} min={1} max={100} onChange={v => put('access.guest.max_waiting', v)} /></FormRow>
        <FormRow label="Jobs per day" tip={pref('access.guest.max_per_day')?.tip}><NumberField w={100} value={Number(pref('access.guest.max_per_day')?.value ?? 50)} min={1} max={10000} onChange={v => put('access.guest.max_per_day', v)} /></FormRow>
      </>}
    </FormSection>}
  </>;
}

/** The page on your Tailscale network, over HTTPS (root): installing the app and notifications need it. */
function Tailscale({ has }: { has: boolean }) {
  const { data } = useQuery({ queryKey: ['tailscale'], queryFn: () => ok(client.GET('/api/access/tailscale')), staleTime: 0, ...OUTSIDE });
  const { data: build } = useBuild();
  const busy = !!build?.running && build.task === 'tailscale';
  if (!data || data.state === 'unavailable') return null;
  const turn = async (on: boolean) => {
    try { await ok(client.PUT('/api/access/tailscale', { body: { on } })); } catch (e) { toast(errorText(e)); throw e; }
    await Promise.all(['tailscale', 'build'].map(k => queryClient.refetchQueries({ queryKey: [k] })));
  };
  const on = data.state !== 'off';
  return <FormSection title="Tailscale" labelWidth={200}>
    <FormRow label="Tailscale" hint={busy ? 'Applying...' : 'Secure address for your devices'}>
      <Toggle label="Tailscale" checked={on} disabled={!on && !has} busy={busy} onChange={turn} /></FormRow>
    {!has && !on && <FormRow label=""><Hint>Set a password for root before allowing other devices.</Hint></FormRow>}
    {data.state === 'starting' && <FormRow label="State"><Hint>Starting...</Hint></FormRow>}
    {data.state === 'login' && data.login && <FormRow label="Sign in"><Group gap="sm">
      <Button tone="primary" onClick={() => window.open(data.login!, '_blank', 'noopener')}>Sign this machine in to Tailscale</Button>
    </Group></FormRow>}
    {data.state === 'no-https' && <FormRow label="HTTPS"><Hint>
      Turn on HTTPS Certificates on the DNS page of Tailscale's admin console (login.tailscale.com/admin/dns).
    </Hint></FormRow>}
    {data.state === 'running' && data.address && <>
      <FormRow label="Address"><Code>{data.address}</Code></FormRow>
      <FormRow label="Your devices" hint="Signed in to the same account">
        <Button size="compact-sm" onClick={() => window.open('https://tailscale.com/download', '_blank', 'noopener')}>Get the Tailscale app</Button>
      </FormRow>
    </>}
  </FormSection>;
}

function AccessPage() {
  const { data } = useAccess();
  if (!data || !data.user) return null;
  const root = data.user.role === 'root';
  return <>
    {data.user.role !== 'guest' && <Password has={root ? data.protected : true} root={root} />}
    {root && <Reach has={data.protected} />}
    {root && <Tailscale has={data.protected} />}
    {(data.protected || !root) && <FormSection title="This browser" labelWidth={200}><FormRow label={`Signed in as ${data.user.name}`}>
      <Button onClick={async () => { await ok(client.POST('/api/access/sign-out')); await queryClient.invalidateQueries(); }}>Sign out</Button>
    </FormRow></FormSection>}
  </>;
}

// ---------------------------------------------------------------- Users (root)
const useUsers = () => useQuery({ queryKey: ['users'], queryFn: () => ok(client.GET('/api/users')) });
/** What root can let each user do (the server's limits.py): one column each. */
const useLimits = () => useQuery({ queryKey: ['limits'], staleTime: Infinity, queryFn: () => ok(client.GET('/api/limits')) });
const useProfiles = () => useQuery({ queryKey: ['profiles'], queryFn: () => ok(client.GET('/api/profiles')) });

/** A one-time password, shown once: root passes it on. Hidden until root asks to see it, and copied with a button. */
function shown(name: string, password: string) {
  void ask({ title: `${name}'s password`, action: 'Done', cancel: null, message: <Stack gap="sm">
    <Secret value={password} what="Password" />
    <Text size="sm" c="dimmed">Give {name} this password. It works only once. {name} chooses a new password at the first sign-in. It is not shown again.</Text>
  </Stack> });
}

function Users() {
  const { data: users } = useUsers(), { data: limits } = useLimits();
  const [name, setName] = useState(''), [err, setErr] = useState('');
  const add = async () => {
    setErr('');
    try { const r = await ok(client.POST('/api/users', { body: { name } })); setName(''); refresh(); shown(r.user.name, r.password); }
    catch (e) { setErr(errorText(e)); }
  };
  const reset = async (id: number, who: string) => {
    if (!await ask({ title: `A new password for ${who}?`, action: 'Reset', message: `${who}'s current password will stop working. ${who} gets a one-time password and chooses a new one at the next sign-in.` })) return;
    try { const r = await ok(client.POST('/api/users/{uid}/reset', { params: { path: { uid: id } } })); shown(who, r.password); refresh(); } catch (e) { toast(errorText(e)); }
  };
  const change = async (id: number, body: { disabled?: boolean; limits?: Record<string, boolean> }) => {
    try { await ok(client.PUT('/api/users/{uid}', { params: { path: { uid: id } }, body })); refresh(); } catch (e) { toast(errorText(e)); }
  };
  return <FormSection title="Users"><FormRow full><Stack gap="sm">
    <Table>
      <thead><tr><th>Name</th><th>Shared spaces</th>{(limits ?? []).map(l => <th key={l.id} title={l.tip}>{l.label}</th>)}<th></th></tr></thead>
      <tbody>{(users || []).filter(u => u.role !== 'guest').map(u => <tr key={u.id}>
        <td>{u.name}{u.role === 'root' && <Tag>root</Tag>}{u.disabled && <Tag>disabled</Tag>}{u.must_set && <Tag title="One-time password unused">not signed in yet</Tag>}</td>
        <td>{u.role === 'root' ? <Text size="sm" c="dimmed">all</Text> : u.profiles.join(', ') || <Text size="sm" c="dimmed">none</Text>}</td>
        {(limits ?? []).map(l => <td key={l.id} title={l.tip}>{u.role === 'root' ? <Text size="sm" c="dimmed">always</Text>
          : <Toggle label={`${u.name}: ${l.label}`} checked={!!u.limits?.[l.id]} onChange={v => change(u.id, { limits: { [l.id]: v } })} />}</td>)}
        <td>{u.role === 'user' && <Group gap={4} wrap="nowrap">
          <Button size="compact-xs" onClick={() => reset(u.id, u.name)}>Reset password</Button>
          <Button size="compact-xs" tone={u.disabled ? 'default' : 'danger'} onClick={() => change(u.id, { disabled: !u.disabled })}>{u.disabled ? 'Enable' : 'Disable'}</Button>
        </Group>}</td>
      </tr>)}</tbody>
    </Table>
    <Group gap="sm" align="flex-start">
      <TextField w={220} placeholder="Name" value={name} onChange={setName} onEnter={() => name.trim() && void add()} aria-label="New user's name" error={err || undefined} />
      <Button tone="primary" disabled={!name.trim()} onClick={add}>Add user</Button>
    </Group>
  </Stack></FormRow></FormSection>;
}

function Spaces() {
  const { data: profiles } = useProfiles();
  const { data: users } = useUsers();
  const [name, setName] = useState(''), [err, setErr] = useState('');
  const add = async () => {
    setErr('');
    try { await ok(client.POST('/api/profiles', { body: { name } })); setName(''); refresh(); } catch (e) { setErr(errorText(e)); }
  };
  const link = async (pid: number, uid: number, on: boolean) => {
    try { await ok(client.PUT('/api/profiles/{pid}/users', { params: { path: { pid } }, body: { user_id: uid, on } })); refresh(); } catch (e) { toast(errorText(e)); }
  };
  const people = (users || []).filter(u => u.role === 'user');
  const shared = (profiles || []).filter(p => !p.own);
  return <FormSection title="Shared spaces"><FormRow full><Stack gap="sm">
    {shared.length > 0 && <Table>
      <thead><tr><th>Space</th>{people.map(u => <th key={u.id}>{u.name}</th>)}</tr></thead>
      <tbody>{shared.map(p => <tr key={p.id}>
        <td>{p.name}</td>
        {people.map(u => <td key={u.id}><Toggle checked={(p.users ?? []).includes(u.name)} label={`${u.name} in ${p.name}`} onChange={v => link(p.id, u.id, v)} /></td>)}
      </tr>)}</tbody>
    </Table>}
    <Group gap="sm" align="flex-start">
      <TextField w={220} placeholder="Name" value={name} onChange={setName} onEnter={() => name.trim() && void add()} aria-label="New space's name" error={err || undefined} />
      <Button tone="primary" disabled={!name.trim()} onClick={add}>Add space</Button>
    </Group>
  </Stack></FormRow></FormSection>;
}

function UsersPage() {
  const { data } = useAccess();
  if (data?.user?.role !== 'root') return null;
  return <><Users /><Spaces /></>;
}

export const settingsPages: SettingsPageDef[] = [
  { key: 'access', label: 'Access', icon: 'lock', order: 0, View: AccessPage },
  { key: 'users', label: 'Users', icon: 'users', order: 1, View: UsersPage, rootOnly: true },
];
