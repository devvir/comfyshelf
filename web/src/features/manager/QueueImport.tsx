// Bringing in another ComfyUI's queue (Tools > Import): what waits there, in its own queue or its Queue Manager's,
// queued here in its order. The engine here should keep its queue across restarts (the Queue Manager pack).
import { useState } from 'react';
import { Group } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { client, errorText, ok } from '../../api/client';
import type { components } from '../../api/schema';
import { Button, Dialog, Hint, KeyValues, Notice, ProgressBar, SectionTitle, TextField, toastError } from '../../ui';
import { installPacks } from './actions';
import { PacksFor } from './PacksFor';

type Check = components['schemas']['QueueCheck'];
const QM = 'https://github.com/QuietNoise/comfyui_queue_manager';

export function QueueImport() {
  const [url, setUrl] = useState('http://127.0.0.1:8188'), [c, setC] = useState<Check | null>(null), [err, setErr] = useState(''), [busy, setBusy] = useState(false);
  const [packs, setPacks] = useState(false);
  const { data: st, refetch } = useQuery({ queryKey: ['queue-import'], queryFn: () => ok(client.GET('/api/manager/queue-import/state')),
    refetchInterval: q => q.state.data?.running ? 700 : false });
  const [waiting, setWaiting] = useState(false);
  const check = async () => {  // a ComfyUI still starting answers in a moment: tried for a while before it is an error
    if (!/^https?:\/\//.test(url)) setUrl('http://' + url.trim());
    const at = /^https?:\/\//.test(url) ? url : 'http://' + url.trim();
    setBusy(true); setErr(''); setC(null); setWaiting(false); setBrought(false);
    for (let tries = 0; ; tries++) {
      try { setC(await ok(client.GET('/api/manager/queue-import', { params: { query: { url: at } } }))); break; }
      catch (e) {
        if (!/not reachable/.test(errorText(e)) || tries >= 10) { setErr(errorText(e)); break; }
        setWaiting(true); await new Promise(r => setTimeout(r, 1500));
      }
    }
    setWaiting(false); setBusy(false);
  };
  const bring = async (source: 'comfyui' | 'manager', from = url) => {
    setBrought(true);
    try { await ok(client.POST('/api/manager/queue-import', { body: { url: from, source } })); await refetch(); } catch (e) { toastError(e); }
  };
  const [brought, setBrought] = useState(false);  // this check's jobs were brought in: no button until the next check
  return <>
    <SectionTitle>Bring in a queue</SectionTitle>
    <Group gap="sm" align="flex-end">
      <TextField label="ComfyUI address" value={url} onChange={v => { setUrl(v); setC(null); }} onCommit={() => url && !busy && !c && check()} w={420} />
      <Button loading={busy} disabled={!url.trim()} onClick={check}>Check</Button>
    </Group>
    {waiting && <Hint mt="sm">No answer from {url} yet. Trying again for a few seconds.</Hint>}
    {err && <Notice tone="warn">{err}</Notice>}
    {c && <>
      <KeyValues rows={[['Queue', `${c.comfyui} waiting`], ...(c.manager ? [['Queue Manager', `${c.manager_pending} waiting`] as [string, string]] : [])]} />
      {!c.here_manager && <Notice tone="warn" title="The queue is not saved">
        <Group gap="sm" mt={4}>Restarting the engine would lose every queued job.<Button size="xs" onClick={() => installPacks([QM])}>Add the Queue Manager</Button></Group>
      </Notice>}
      {!brought && <Group gap="sm" mt="md">
        {c.comfyui > 0 && <Button tone="primary" disabled={!!st?.running} onClick={() => bring('comfyui')}>Bring in {c.comfyui} jobs</Button>}
        {c.manager_pending > 0 && <Button tone="primary" disabled={!!st?.running} onClick={() => bring('manager')}>Bring in {c.manager_pending} from the Queue Manager</Button>}
        {!c.comfyui && !c.manager_pending && <Hint>The queue is empty.</Hint>}
      </Group>}
    </>}
    {st && st.total > 0 && <Group gap="sm" mt="md">
      {st.running && <ProgressBar w={200} value={100 * st.done / st.total} />}
      <Hint>{st.added} queued{st.skipped ? ` · ${st.skipped} already queued` : ''}{st.lacking ? ` · ${st.lacking} need missing nodes` : ''}{st.failed ? ` · ${st.failed} rejected` : ''} · {st.done} of {st.total}</Hint>
    </Group>}
    {st && !st.running && Object.keys(st.missing).length > 0 && <Notice tone="warn" title="Missing nodes">
      {Object.entries(st.missing).map(([t, n]) => <div key={t}>{t}: {n} job{n === 1 ? '' : 's'}</div>)}
      <Group gap="sm" mt={6}><Button size="xs" tone="primary" onClick={() => setPacks(true)}>Install...</Button>
        {st.source && <Button size="xs" onClick={() => { if (st.url) setUrl(st.url); bring(st.source as 'comfyui' | 'manager', st.url ?? url); }}>Bring in the {st.lacking}</Button>}</Group>
    </Notice>}
    {st && Object.keys(st.reasons).length > 0 && <Notice tone="warn" title="Rejected by the engine">{Object.entries(st.reasons).map(([r, n]) => <div key={r}>{n} × {r}</div>)}</Notice>}
    <Dialog opened={packs} onClose={() => setPacks(false)} title="Missing nodes" subtitle={Object.keys(st?.missing ?? {}).join(', ')} size={760}>
      {packs && st && <PacksFor types={Object.keys(st.missing)} onClose={() => setPacks(false)} />}
    </Dialog>
    {st?.error && <Notice>{st.error}</Notice>}
  </>;
}
