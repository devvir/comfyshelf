// Before the page: signing in when there's a password, and on the first visit, whether to set one. The server
// decides (app/access.py); a "sign in" answer to any request brings the sign-in back.
import { useEffect, useState, type ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Group } from '@mantine/core';
import { client, errorText, ok, signedOut } from '../../api/client';
import { queryClient } from '../../api/queries';
import { Button, Hint, TextField } from '../../ui';
import s from './AccessGate.module.css';

export const useAccess = () => useQuery({ queryKey: ['access'], queryFn: () => ok(client.GET('/api/access')), staleTime: 60_000 });
const again = () => queryClient.invalidateQueries({ queryKey: ['access'] });

function Card({ title, children }: { title: string; children: ReactNode }) {
  return <div className={s.page}><form className={s.card} onSubmit={e => e.preventDefault()}>
    <h1 className={s.brand}>ComfyShelf</h1><h2 className={s.title}>{title}</h2>{children}
  </form></div>;
}

function SignIn() {
  const [pw, setPw] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true); setErr('');
    try { await ok(client.POST('/api/access/sign-in', { body: { password: pw } })); await queryClient.invalidateQueries(); }
    catch (e) { setErr(errorText(e)); setBusy(false); }
  };
  return <Card title="Sign in">
    <TextField type="password" label="Password" value={pw} onChange={setPw} onCommit={() => pw && !busy && void go()} data-autofocus autoFocus error={err || undefined} />
    <Button type="submit" tone="primary" loading={busy} disabled={!pw} onClick={go}>Sign in</Button>
  </Card>;
}

function FirstVisit() {
  const [pw, setPw] = useState(''), [repeat, setRepeat] = useState(''), [err, setErr] = useState('');
  const set = async () => {
    try { await ok(client.PUT('/api/access/password', { body: { password: pw } })); await again(); } catch (e) { setErr(errorText(e)); }
  };
  const open = async () => { try { await ok(client.POST('/api/access/open')); await again(); } catch (e) { setErr(errorText(e)); } };
  const same = pw === repeat;
  return <Card title="A password for ComfyShelf?">
    <Hint>Optional. Settings can change it later.</Hint>
    <TextField type="password" label="Password" value={pw} onChange={setPw} autoFocus />
    <TextField type="password" label="Again" value={repeat} onChange={setRepeat} error={repeat && !same ? 'Not the same' : err || undefined} />
    <Group justify="space-between">
      <Button onClick={open}>Leave it open</Button>
      <Button type="submit" tone="primary" disabled={!pw || !same} onClick={set}>Set password</Button>
    </Group>
  </Card>;
}

export function AccessGate({ children }: { children: ReactNode }) {
  const { data, error } = useAccess();
  useEffect(() => { const f = () => void again(); signedOut.add(f); return () => { signedOut.delete(f); }; }, []);
  if (error) return <Card title="Can't reach ComfyShelf"><Hint>{errorText(error)}</Hint><Button onClick={() => again()}>Try again</Button></Card>;
  if (!data) return null;
  if (data.protected && !data.signed_in) return <SignIn />;
  if (!data.protected && !data.asked) return <FirstVisit />;
  return <>{children}</>;
}
