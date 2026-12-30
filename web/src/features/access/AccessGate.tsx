// Before the page: signing in (a name and a password; the guest without one, when root lets it in), on the
// first visit whether root wants a password, and for a user on the password root gave them, their own. The
// server decides (app/access.py, app/users.py); a "sign in" answer to any request brings the sign-in back.
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Code, Group, Text } from '../../ui';
import { client, errorText, ok, serverDown, signedOut } from '../../api/client';
import { queryClient } from '../../api/queries';
import { Button, Hint, ProgressBar, TextField } from '../../ui';
import { identity } from './identity';
import s from './AccessGate.module.css';

import { useAccess } from '../../app/who';
export { useAccess };
export const again = () => queryClient.invalidateQueries({ queryKey: ['access'] });
/** Root in another user's own space: images and videos are looked at and deleted there, and nothing else changes
 *  (app/may.py, adds). What would change the space is not offered. */
export const useLookOnly = () => useAccess().data?.can_add === false;

function Card({ title, children }: { title: string; children: ReactNode }) {
  return <div className={s.page}><form className={s.card} onSubmit={e => e.preventDefault()}>
    <h1 className={s.brand}>ComfyShelf</h1><h2 className={s.title}>{title}</h2>{children}
  </form></div>;
}

function SignIn({ guest, open }: { guest: boolean; open: boolean }) {
  const [name, setName] = useState('root'), [pw, setPw] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true); setErr('');
    try { await ok(client.POST('/api/access/sign-in', { body: { name, password: pw } })); await queryClient.invalidateQueries(); }
    catch (e) { setErr(errorText(e)); setBusy(false); }
  };
  const asGuest = async () => {
    setBusy(true); setErr('');
    try { await ok(client.POST('/api/access/sign-in/guest')); await queryClient.invalidateQueries(); }
    catch (e) { setErr(errorText(e)); setBusy(false); }
  };
  if (open) return <Card title="Sign in">
    <Text size="sm">Root has no password yet, so only the machine ComfyShelf runs on can use ComfyShelf.</Text>
    <Text size="sm">Set root's password on that machine, in Settings &gt; Access, or by running <Code>./shelf password set</Code>. Then sign in here.</Text>
  </Card>;
  return <Card title="Sign in">
    <TextField label="Name" value={name} onChange={setName} autoComplete="username" onFocus={e => e.currentTarget.select()} />
    {/* Enter signs in, the button does: leaving the field never (a password the browser filled in signed root back in
        when the name was clicked to type another) */}
    <TextField type="password" label="Password" value={pw} onChange={setPw} onEnter={() => pw && name.trim() && !busy && void go()} data-autofocus autoFocus
      autoComplete="current-password" error={err || undefined} />
    <Group justify="space-between">
      {guest ? <Button onClick={asGuest} disabled={busy}>Continue as guest</Button> : <span />}
      <Button type="submit" tone="primary" loading={busy} disabled={!pw || !name.trim()} onClick={go}>Sign in</Button>
    </Group>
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
    <Hint>A password is optional while ComfyShelf is only used on this machine. You can set a password later in Settings {'>'} Access.</Hint>
    <TextField type="password" label="Password" value={pw} onChange={setPw} autoFocus autoComplete="new-password" />
    <TextField type="password" label="Again" value={repeat} onChange={setRepeat} autoComplete="new-password" error={repeat && !same ? 'The passwords do not match.' : err || undefined} />
    <Group justify="space-between">
      <Button onClick={open}>No password</Button>
      <Button type="submit" tone="primary" disabled={!pw || !same} onClick={set}>Set password</Button>
    </Group>
  </Card>;
}

/** A user on the password root gave them: their own, before anything else. */
function OwnPassword({ name }: { name: string }) {
  const [pw, setPw] = useState(''), [repeat, setRepeat] = useState(''), [err, setErr] = useState('');
  const set = async () => {
    try { await ok(client.PUT('/api/access/password', { body: { password: pw } })); await again(); } catch (e) { setErr(errorText(e)); }
  };
  const same = pw === repeat;
  return <Card title={`Welcome, ${name}`}>
    <Hint>The password you were given works only once. Choose a new password.</Hint>
    <TextField type="password" label="New password" value={pw} onChange={setPw} autoFocus autoComplete="new-password" />
    <TextField type="password" label="Again" value={repeat} onChange={setRepeat} autoComplete="new-password" error={repeat && !same ? 'The passwords do not match.' : err || undefined} />
    <Group justify="space-between">
      <Button onClick={async () => { await ok(client.POST('/api/access/sign-out')); await queryClient.invalidateQueries(); }}>Sign out</Button>
      <Button type="submit" tone="primary" disabled={!pw || !same} onClick={set}>Set password</Button>
    </Group>
  </Card>;
}

export async function switchProfile(id: number) {
  await ok(client.PUT('/api/access/profile', { body: { id } }));
  await queryClient.invalidateQueries();
}

const RETRY_MS = 1500, RETRIES = 8;  // twelve seconds: a server restarting (an update) is back within that

/** Whether the browser says this device has a connection at all. The one cause of an unreachable server the page can
 * know: every other one (the server, the network between) looks the same from here, and is not guessed at. */
function useOnline(): boolean {
  const [on, setOn] = useState(() => navigator.onLine);
  useEffect(() => {
    const f = () => setOn(navigator.onLine);
    window.addEventListener('online', f); window.addEventListener('offline', f);
    return () => { window.removeEventListener('online', f); window.removeEventListener('offline', f); };
  }, []);
  return on;
}
const AWAY = 'ComfyShelf is not reachable. Trying again…', OFFLINE = 'This device is offline. Trying again…';

/** The server does not answer: asked again by itself for a while, saying so, before the page gives up and leaves it
 * to a button. */
function Unreachable({ error }: { error: unknown }) {
  const online = useOnline();
  const [tries, setTries] = useState(0);
  const waiting = tries < RETRIES;
  useEffect(() => {
    if (!waiting) return;
    const t = setTimeout(() => { void again().finally(() => setTries(n => n + 1)); }, RETRY_MS);
    return () => clearTimeout(t);
  }, [tries, waiting]);
  if (waiting) return <Card title="Connecting to ComfyShelf"><Hint>{online ? AWAY : OFFLINE}</Hint><ProgressBar value={100} animated aria-label="Trying again" /></Card>;
  return <Card title="Can't reach ComfyShelf"><Hint>{errorText(error)}</Hint><Button onClick={() => setTries(0)}>Try again</Button></Card>;
}

/** The server stopped answering in the middle of a session (an update restarts it, a network drops). The page stays as it is: what
 * is loaded, open and typed is the page's own. A small notice floats over it, pushing nothing, and the server is
 * asked again until it answers; then everything shown is read again. */
function Away() {
  const online = useOnline();
  useEffect(() => {
    const t = setInterval(() => void again(), RETRY_MS);
    return () => { clearInterval(t); void queryClient.invalidateQueries(); };  // back: what is shown may be old
  }, []);
  return <div className={s.away} role="status">{online ? AWAY : OFFLINE}</div>;
}

export function AccessGate({ children }: { children: ReactNode }) {
  const { data, error } = useAccess();
  useEffect(() => { const f = () => void again(); signedOut.add(f); return () => { signedOut.delete(f); }; }, []);
  useEffect(() => {  // gone mid-session: asked once (not while the gate already asks), then waited for here
    const f = () => { if (queryClient.getQueryState(['access'])?.fetchStatus !== 'fetching') void again(); };
    serverDown.add(f);
    return () => { serverDown.delete(f); };
  }, []);
  const uid = data?.signed_in ? data.user?.id ?? null : null, space = data?.profile?.id ?? null, root = data?.user?.role === 'root', known = !!data;
  const at = useRef(0);
  at.current = data?.now ?? 0;
  useEffect(() => { if (known) identity({ user: uid, root, space }, at.current); }, [known, uid, root, space]);
  // asked again, the error is gone until the answer: the card stays through that (it went blank and came back at each
  // try, and its count of tries started over), until the server answers
  const failed = useRef<unknown>(null);
  if (error) failed.current = error; else if (data) failed.current = null;
  // never answered yet: there is no page to show. Answered before: the page stays, and says the server is away
  if (!data && (error || failed.current)) return <Unreachable error={error ?? failed.current} />;
  if (!data) return null;
  if (!data.signed_in) return <SignIn guest={data.guest} open={!data.protected} />;
  if (!data.protected && !data.asked) return <FirstVisit />;
  if (data.user?.must_set) return <OwnPassword name={data.user.name} />;
  return <>{children}{error || data.away ? <Away /> : null}</>;
}
