// The packs that have some node types (ComfyUI-Manager's map), installed at a click: the canvas's missing nodes, a
// queue brought in whose jobs need nodes this engine lacks.
import { useEffect, useState } from 'react';
import { Group } from '@mantine/core';
import { client, ok } from '../../api/client';
import { queryClient, useBuild } from '../../api/queries';
import { ask, Button, Check, Hint, Link, Notice, ProgressBar, Table, toast, toastError } from '../../ui';
import { installPacks, short } from './actions';
import { BuildLog } from './BuildLog';
import s from './ManagerView.module.css';

type Packs = Record<string, { url: string; title: string }[]>;
type Phase = 'pick' | 'building' | 'starting' | 'done' | 'failed';

/** The engine's node definitions again, fresh (after it was rebuilt). */
export const reloadNodes = () => queryClient.fetchQuery({ queryKey: ['canvas-nodes'], staleTime: 0,
  queryFn: () => ok(client.GET('/api/canvas/nodes', { params: { query: { fresh: true } } })) });

/** The packs that have the missing node types (one ticked per type), installed at a click: added, the engine
 * rebuilt and restarted, the node definitions reloaded; done when the workflow lacks none of them. */
export function PacksFor({ types, onClose }: { types: string[]; onClose: () => void }) {
  const [found, setFound] = useState<Packs | null>(null), [error, setError] = useState('');
  const [picked, setPicked] = useState<Set<string>>(new Set()), [phase, setPhase] = useState<Phase>('pick'), [log, setLog] = useState(false);
  const { data: build } = useBuild();
  useEffect(() => {
    ok(client.POST('/api/manager/missing', { body: { types } })).then(f => {
      setFound(f);
      setPicked(new Set(Object.values(f).map(ps => ps[0]?.url).filter((u): u is string => !!u)));
    }, e => setError(String(e.message)));
  }, [types]);
  useEffect(() => {  // the build ended
    if (phase === 'building' && build?.running === false && build.ok != null) setPhase(build.ok ? 'starting' : 'failed');
  }, [phase, build?.running, build?.ok]);
  useEffect(() => {  // then the engine restarts: wait for it to answer with the new nodes
    if (phase !== 'starting') return;
    let tries = 0;
    const t = setInterval(async () => {
      const d = await reloadNodes().catch(() => null);
      if (d && types.every(x => x in d.nodes)) { clearInterval(t); setPhase('done'); toast('Installed'); onClose(); }
      else if (++tries > 60) { clearInterval(t); setPhase('done'); }
    }, 3000);
    return () => clearInterval(t);
  }, [phase]);  // eslint-disable-line react-hooks/exhaustive-deps
  const packs = new Map<string, { title: string; types: string[] }>();
  for (const [t, ps] of Object.entries(found ?? {})) for (const p of ps) packs.set(p.url, { title: p.title, types: [...(packs.get(p.url)?.types ?? []), t] });
  const none = types.filter(t => found && !found[t]?.length);
  const install = async () => {
    if (!await ask({ title: `Install ${picked.size} pack${picked.size === 1 ? '' : 's'}?`, message: 'The engine restarts with them: running jobs stop.', action: 'Install' })) return;
    try { setPhase('building'); await installPacks([...picked]); } catch (e) { setPhase('pick'); toastError(e); }
  };
  const busy = phase === 'building' || phase === 'starting';
  return <>
    {error && <Notice>{error}</Notice>}
    {!found && !error && <Hint>Looking them up...</Hint>}
    <Table><tbody>{[...packs].map(([url, p]) => <tr key={url}>
      <td style={{ width: 1 }}><Check aria-label={p.title} checked={picked.has(url)} disabled={busy}
        onChange={on => setPicked(x => { const n = new Set(x); if (on) n.add(url); else n.delete(url); return n; })} /></td>
      <td><Link href={url}>{p.title}</Link><Hint>{short(url)}</Hint></td>
      <td className={s.typesCell}>{p.types.join(', ')}</td>
    </tr>)}</tbody></Table>
    {none.length > 0 && <Hint mt="sm">In no known pack: {none.join(', ')}</Hint>}
    {phase === 'failed' && <Notice>The install failed</Notice>}
    {phase === 'done' && <Notice tone="warn">The engine still lacks some: see its log in the Manager</Notice>}
    <Group justify="flex-end" mt="md">
      {busy && <span className={s.installing}>{phase === 'starting' ? 'Starting the engine' : `Installing: ${build?.step ?? 'starting'}`}...<ProgressBar w={80} value={100} animated /></span>}
      {(busy || phase === 'failed') && <Button onClick={() => setLog(true)}>Log</Button>}
      <Button tone="primary" disabled={!picked.size || busy} onClick={install}>{picked.size ? `Install ${picked.size}` : 'Install'}</Button>
    </Group>
    <BuildLog opened={log} onClose={() => setLog(false)} />
  </>;
}
