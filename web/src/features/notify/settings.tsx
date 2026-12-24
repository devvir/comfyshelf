// Settings > App and notifications: installing the app on this device, notifications on this device, what each
// user is told about, their devices, and root's switch for push services (app/notify.py).
import { K } from '../../api/keys';
import { useEffect, useState } from 'react';
import { Group, Text } from '../../ui';
import { useQuery } from '@tanstack/react-query';
import { client, errorText, ok } from '../../api/client';
import { hopeful, over } from '../../api/hopeful';
import { prefSet } from '../../api/prefs';
import { queryClient, usePrefs } from '../../api/queries';
import type { SettingsPageDef } from '../../app/settingsPages';
import { Button, FormRow, FormSection, Hint, Table, Tag, toast, Toggle } from '../../ui';
import { useAccess } from '../access/AccessGate';
import { canInstall, canPush, install, installed, ios, myEndpoint, onOffer, secure, turnOff, turnOn } from './device';
import { useUi } from '../../store/ui';
import { plural } from '../../lib/format';

const KEY = ['notify'];
const read = () => ok(client.GET('/api/notify'));
type Notify = Awaited<ReturnType<typeof read>>;
const useNotify = () => useQuery({ queryKey: KEY, queryFn: read });
const again = () => queryClient.invalidateQueries({ queryKey: KEY });
const when = (t: number | null) => (t ? new Date(t * 1000).toLocaleString() : 'not yet');
const NEEDS_HTTPS = 'Notifications need a secure address. Turn on Tailscale in Settings > Access.';

function InstallRow() {
  const [, redraw] = useState(0);
  useEffect(() => onOffer(() => redraw(n => n + 1)), []);
  const go = async () => { if (await install()) toast('ComfyShelf installed'); };
  return <FormRow label="App">
    {installed() ? <Text size="sm">Installed</Text>
      : canInstall() ? <Button tone="primary" onClick={go}>Install</Button>
        : !secure() ? <Hint>{NEEDS_HTTPS}</Hint>
          : ios() ? <Hint>In Safari, tap Share, then Add to Home Screen.</Hint>
            : <Hint>Choose Install ComfyShelf in the browser menu.</Hint>}
  </FormRow>;
}

/** Keys and the mouse stay in ComfyShelf (features/shell/stay.ts): this browser's choice. */
function StayRow() {
  const stay = useUi(s => s.stay), set = useUi(s => s.set);
  return <FormRow label="Keep browser shortcuts inside ComfyShelf">
    <Toggle label="Keep browser shortcuts inside ComfyShelf" checked={stay !== false} onChange={v => set({ stay: v })} /></FormRow>;
}

function ThisDevice() {
  const { data } = useNotify();
  const [mine, setMine] = useState<string | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState('');
  useEffect(() => { void myEndpoint().then(setMine); }, [data]);
  const here = data?.devices.find(d => d.endpoint === mine);
  const flip = async (on: boolean) => {
    setBusy(true); setErr('');
    try {
      if (on) { const why = await turnOn(data!.key); if (why) setErr(why); } else await turnOff(here?.id);
      setMine(await myEndpoint()); await again();
    } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  };
  const blocked = !canPush() ? (secure() ? 'This browser cannot show notifications from ComfyShelf.' : NEEDS_HTTPS)
    : ios() && !installed() ? 'On an iPhone or iPad, install the app first.'
      : data && !data.allowed ? 'Root has turned notifications off.' : null;
  return <FormSection title="This device" labelWidth={200}>
    <InstallRow />
    <StayRow />
    <FormRow label="Notifications" hint={err || undefined}>
      {blocked ? <Hint>{blocked}</Hint> : <Group gap="sm">
        <Toggle label="Notifications on this device" checked={!!here} disabled={!data || busy} onChange={flip} />
        {!!data?.devices.length && <Button size="compact-sm" onClick={async () => {
          try { const r = await ok(client.POST('/api/notify/test')); toast(`Sent to ${plural(r.devices, 'device')}`); } catch (e) { toast(errorText(e)); }
        }}>Send a test</Button>}
      </Group>}
    </FormRow>
  </FormSection>;
}

function Events() {
  const { data } = useNotify();
  if (!data) return null;
  const set = async (event: string, on: boolean) => {
    try { await hopeful([over<Notify | undefined>(KEY[0], d => d && { ...d, events: d.events.map(e => e.id === event ? { ...e, on } : e) })],
      () => ok(client.PUT('/api/notify/events/{event}', { params: { path: { event } }, body: { on } }))); } catch (e) { toast(errorText(e)); }
    void again();
  };
  return <FormSection title="Notify me about" labelWidth={200}>
    {data.events.map(e => <FormRow key={e.id} label={e.label}>
      <Toggle label={e.label} checked={e.on} onChange={v => set(e.id, v)} /></FormRow>)}
  </FormSection>;
}

function Devices() {
  const { data } = useNotify();
  const [mine, setMine] = useState<string | null>(null);
  useEffect(() => { void myEndpoint().then(setMine); }, [data]);
  if (!data?.devices.length) return null;
  const remove = async (id: number, endpoint: string) => {
    try { await hopeful([over<Notify | undefined>(KEY[0], d => d && { ...d, devices: d.devices.filter(x => x.id !== id) })],
      async (): Promise<unknown> => endpoint === mine ? turnOff(id) : ok(client.DELETE('/api/notify/devices/{id}', { params: { path: { id } } }))); }
    catch (e) { toast(errorText(e)); }
    void again();
  };
  return <FormSection title="Your devices"><FormRow full><Table>
    <thead><tr><th>Device</th><th>Last notified</th><th></th></tr></thead>
    <tbody>{data.devices.map(d => <tr key={d.id}>
      <td>{d.name}{d.endpoint === mine && <Tag>this one</Tag>}</td>
      <td><Text size="sm" c="dimmed">{when(d.last_ok)}</Text></td>
      <td><Button size="compact-xs" tone="danger" onClick={() => remove(d.id, d.endpoint)}>Remove</Button></td>
    </tr>)}</tbody>
  </Table></FormRow></FormSection>;
}

/** root: notifications through the browsers' push services, for everyone. */
function Push() {
  const prefs = usePrefs();
  const me = prefs.data?.find(p => p.key === 'notify.push.on'), on = me?.value !== false;
  const put = async (value: boolean) => {
    try { await hopeful(prefSet('notify.push.on', value), () => ok(client.PUT('/api/prefs', { body: { key: 'notify.push.on', value } }))); }
    catch (e) { toast(errorText(e)); }
    void queryClient.invalidateQueries({ queryKey: [K.prefs] }); void again();
  };
  return <FormSection title="For everyone" labelWidth={200}>
    <FormRow label="Push services" tip={me?.tip} hint="Delivered encrypted by Google, Apple or Mozilla">
      <Toggle label="Notifications through push services" checked={on} onChange={put} /></FormRow>
  </FormSection>;
}

function NotifyPage() {
  const { data } = useAccess();
  if (!data?.user) return null;
  if (data.user.role === 'guest') return <FormSection title="This device" labelWidth={200}><InstallRow /><StayRow /></FormSection>;
  return <><ThisDevice /><Events /><Devices />{data.user.role === 'root' && <Push />}</>;
}

export const settingsPages: SettingsPageDef[] = [
  { key: 'notify', label: 'App and notifications', icon: 'bell', order: 3, View: NotifyPage },
];
