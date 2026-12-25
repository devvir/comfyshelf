// The packs that have some node types (ComfyUI-Manager's map), installed at a click: the canvas's missing nodes, a
// queue brought in whose jobs need nodes this engine lacks.
import { K } from '../../api/keys';
import { useEffect, useState } from 'react';
import { Group } from '../../ui';
import { client, ok } from '../../api/client';
import { queryClient, useBuild } from '../../api/queries';
import { onEvent, whileDown } from '../../lib/events';
import { ask, Button, Check, ExpandButton, Hint, Link, Notice, ProgressBar, Table, toast, toastError } from '../../ui';
import { installPacks, short } from './actions';
import { BuildLog } from './BuildLog';
import s from './ManagerView.module.css';
import { plural } from '../../lib/format';

type Ref = { url: string; title: string; stars?: number };
type Packs = Record<string, Ref[]>;

/** One pack per node type, as few as can be: one already chosen when it has that type too, else the most starred
 * (the original, nearly always; the others are forks and bundles copying it). */
function choose(found: Packs): Set<string> {
  const chosen = new Set<string>();
  for (const ps of Object.values(found)) if (ps.length && !ps.some(p => chosen.has(p.url))) chosen.add(ps[0].url);
  return chosen;
}
const starsText = (n?: number) => !n ? '' : n >= 1000 ? `★ ${(n / 1000).toFixed(1)}k` : `★ ${n}`;
type Phase = 'pick' | 'building' | 'starting' | 'done' | 'failed';

/** The engine's node definitions again, fresh (after it was rebuilt). */
export const reloadNodes = () => queryClient.fetchQuery({ queryKey: [K.canvasNodes], staleTime: 0,
  queryFn: () => ok(client.GET('/api/canvas/nodes', { params: { query: { fresh: true } } })) });

/** The packs that have the missing node types (the chosen ones ticked, the others behind "Others"), installed at a click: added, the engine
 * rebuilt and restarted, the node definitions reloaded; done when the workflow lacks none of them. */
export function PacksFor({ types, onClose }: { types: string[]; onClose: () => void }) {
  const [found, setFound] = useState<Packs | null>(null), [error, setError] = useState('');
  const [picked, setPicked] = useState<Set<string>>(new Set()), [chosen, setChosen] = useState<Set<string>>(new Set()), [others, setOthers] = useState(false), [phase, setPhase] = useState<Phase>('pick'), [log, setLog] = useState(false);
  const { data: build } = useBuild();
  useEffect(() => {
    ok(client.POST('/api/manager/missing', { body: { types } })).then(f => {
      const c = choose(f);
      setFound(f); setChosen(c); setPicked(new Set(c));
    }, e => setError(String(e.message)));
  }, [types]);
  useEffect(() => {  // the build ended
    if (phase === 'building' && build?.running === false && build.ok != null) setPhase(build.ok ? 'starting' : 'failed');
  }, [phase, build?.running, build?.ok]);
  useEffect(() => {  // then the engine restarts: its nodes read when it answers again (engine.back), with the new ones
    if (phase !== 'starting') return;
    let over = false;
    const look = async () => {
      const d = await reloadNodes().catch(() => null);
      if (!over && d && types.every(x => x in d.nodes)) { over = true; setPhase('done'); toast('Installed'); onClose(); }
    };
    const stop = onEvent(['engine.back', 'build.changed', 'stream.back'], () => void look()), asked = whileDown(() => void look());
    void look();  // it may be back already
    const t = setTimeout(() => { if (!over) { over = true; setPhase('done'); } }, 180_000);
    return () => { over = true; stop(); asked(); clearTimeout(t); };
  }, [phase]);  // eslint-disable-line react-hooks/exhaustive-deps
  const busy = phase === 'building' || phase === 'starting';
  const packs = new Map<string, { title: string; stars?: number; types: string[] }>();
  for (const [t, ps] of Object.entries(found ?? {})) for (const p of ps) packs.set(p.url, { title: p.title, stars: p.stars, types: [...(packs.get(p.url)?.types ?? []), t] });
  const main = [...packs].filter(([u]) => chosen.has(u)), rest = [...packs].filter(([u]) => !chosen.has(u));
  const row = ([url, p]: [string, { title: string; stars?: number; types: string[] }]) => <tr key={url}>
    <td style={{ width: 1 }}><Check aria-label={p.title} checked={picked.has(url)} disabled={busy}
      onChange={on => setPicked(x => { const n = new Set(x); if (on) n.add(url); else n.delete(url); return n; })} /></td>
    <td style={{ flex: 1, overflowWrap: 'anywhere' }}><Link href={url}>{p.title}</Link><Hint>{short(url)}</Hint></td>
    <td className={s.typesCell}>{starsText(p.stars)}</td>
    <td className={s.typesCell} data-row>{p.types.join(', ')}</td>
  </tr>;
  const none = types.filter(t => found && !found[t]?.length);
  const own = (t: string) => /^Shelf[A-Z]/.test(t);  // ComfyShelf's own nodes (engine/comfyshelf_*): no pack has them
  const install = async () => {
    if (!await ask({ title: `Install ${plural(picked.size, 'pack')}?`, message: 'Installing restarts the engine. Any running job will be cancelled.', action: 'Install' })) return;
    try { setPhase('building'); await installPacks([...picked]); } catch (e) { setPhase('pick'); toastError(e); }
  };
  return <>
    {error && <Notice>{error}</Notice>}
    {!found && !error && <Hint>Finding node packs...</Hint>}
    <Table stacked><tbody>{main.map(row)}</tbody></Table>
    {rest.length > 0 && <Group gap={4} mt="sm"><ExpandButton open={others} onToggle={() => setOthers(x => !x)} label="Other packs with these nodes" />
      <Hint>Other packs with these nodes ({rest.length})</Hint></Group>}
    {others && <Table stacked><tbody>{rest.map(row)}</tbody></Table>}
    {none.some(own) && <Hint mt="sm">{none.filter(own).join(', ')} {none.filter(own).length === 1 ? 'is a node' : 'are nodes'} of ComfyShelf's own, built into the engine. The engine running was built before {none.filter(own).length === 1 ? 'it was' : 'they were'} added. Update ComfyShelf to build the engine again.</Hint>}
    {none.some(t => !own(t)) && <Hint mt="sm">No known pack provides: {none.filter(t => !own(t)).join(', ')}</Hint>}
    {phase === 'failed' && <Notice>The install failed. The build log in Tools {'>'} Node packs shows the reason.</Notice>}
    {phase === 'done' && <Notice tone="warn">Some nodes are still missing after the install. See the engine log under Tools.</Notice>}
    <Group justify="flex-end" mt="md">
      {busy && <span className={s.installing}>{phase === 'starting' ? 'Starting the engine' : `Installing: ${build?.step ?? 'starting'}`}...<ProgressBar w={80} value={100} animated /></span>}
      {(busy || phase === 'failed') && <Button onClick={() => setLog(true)}>Log</Button>}
      <Button tone="primary" disabled={!picked.size || busy} onClick={install}>{picked.size ? `Install ${plural(picked.size, 'pack')}` : 'Install'}</Button>
    </Group>
    <BuildLog opened={log} onClose={() => setLog(false)} />
  </>;
}
