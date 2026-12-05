// Settings > Access: the page's password (set, change, remove), other devices (remote access), signing out.
import { useState } from 'react';
import { Group } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { client, errorText, ok } from '../../api/client';
import { queryClient, useBuild } from '../../api/queries';
import type { SettingsPageDef } from '../../app/settingsPages';
import { ask, Button, Code, FormRow, FormSection, Hint, toast, Toggle, TextField } from '../../ui';
import { useAccess } from './AccessGate';

const refresh = () => { for (const k of ['access', 'remote', 'build']) queryClient.invalidateQueries({ queryKey: [k] }); };

function Password({ has }: { has: boolean }) {
  const [current, setCurrent] = useState(''), [pw, setPw] = useState(''), [repeat, setRepeat] = useState(''), [err, setErr] = useState('');
  const save = async (password: string | null) => {
    setErr('');
    try {
      await ok(client.PUT('/api/access/password', { body: { password, current: has ? current : null } }));
      toast(password ? 'Password saved' : 'Password removed');
      setCurrent(''); setPw(''); setRepeat(''); refresh();
    } catch (e) { setErr(errorText(e)); }
  };
  return <FormSection title="Password" labelWidth={200}>
    {has && <FormRow label="Current"><TextField type="password" value={current} onChange={setCurrent} aria-label="Current password" /></FormRow>}
    <FormRow label={has ? 'New' : 'Password'}>
      <TextField type="password" value={pw} onChange={setPw} aria-label="New password" /></FormRow>
    <FormRow label="Again"><TextField type="password" value={repeat} onChange={setRepeat} aria-label="New password again" error={repeat && repeat !== pw ? 'Not the same' : undefined} /></FormRow>
    <FormRow label="">
      <Group gap="sm">
        <Button tone="primary" disabled={!pw || pw !== repeat || (has && !current)} onClick={() => save(pw)}>{has ? 'Change' : 'Set'}</Button>
        {has && <Button tone="danger" disabled={!current} onClick={() => save(null)}>Remove</Button>}
        {err && <Hint tone="error">{err}</Hint>}
      </Group>
    </FormRow>
  </FormSection>;
}

function Remote({ has }: { has: boolean }) {
  const { data, error } = useQuery({ queryKey: ['remote'], queryFn: () => ok(client.GET('/api/access/remote')), staleTime: 0 });
  const { data: build } = useBuild();
  const busy = !!build?.running && build.task === 'remote';
  const set = async (on: boolean) => {
    if (on && !await ask({ title: 'Allow access from other devices?', action: 'Allow', danger: !has,
      message: has ? 'Other devices will need the password to sign in.' : 'No password is set. Anyone on your network could use ComfyShelf.' })) return;
    try { await ok(client.PUT('/api/access/remote', { body: { on } })); } catch (e) { toast(errorText(e)); }
    setTimeout(refresh, 4000);
  };
  return <FormSection title="Remote access" labelWidth={200}>
    <FormRow label="Allow other devices" hint={busy ? 'Applying...' : error ? errorText(error) : undefined}>
      <Toggle checked={!!data?.on} disabled={!data || busy} label="Allow other devices" onChange={set} /></FormRow>
    {data?.on && data.address && <FormRow label="Address"><Code>{data.address}</Code></FormRow>}
  </FormSection>;
}

function AccessPage() {
  const { data } = useAccess();
  if (!data) return null;
  return <>
    <Password has={data.protected} />
    <Remote has={data.protected} />
    {data.protected && <FormSection title="This browser" labelWidth={200}><FormRow label="">
      <Button onClick={async () => { await ok(client.POST('/api/access/sign-out')); await queryClient.invalidateQueries(); }}>Sign out</Button>
    </FormRow></FormSection>}
  </>;
}

export const settingsPages: SettingsPageDef[] = [{ key: 'access', label: 'Access', icon: 'lock', order: 0, View: AccessPage }];
