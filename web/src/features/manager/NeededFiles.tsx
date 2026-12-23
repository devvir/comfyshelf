// What a tool needs that the engine lacks (Enhance's detectors, say), added from where it is asked for: model files
// downloaded into their folder, node packs installed. Root's to do; anyone else sees where each comes from.
import { useEffect, useRef, useState } from 'react';
import { useBuild, useDownloads } from '../../api/queries';
import { onEvent, whileDown } from '../../lib/events';
import { ask, Button, MissingNotice, toastError, type Needed } from '../../ui';
import { GetFile } from '../downloads/GetFile';
import { useAccess } from '../access/AccessGate';
import { download, installPacks } from './actions';

const PACK = 'custom_nodes', ENGINE = 'engine', MODELS = 'models/';  // where each comes from (app/nodes_needed.py)
const isPack = (m: Needed) => m.where === PACK || m.where === ENGINE;  // added by rebuilding the engine

/** The notice, with Download beside each model file, Install beside each node pack, and Download all. changed: read
 * the needs again (a download ended, the engine is back with a new pack). */
export function NeededFiles({ items, blocking, changed }: { items: Needed[]; blocking: boolean; changed: () => void }) {
  const root = useAccess().data?.user?.role === 'root';
  const { data: dl } = useDownloads(), { data: build } = useBuild();
  const [installing, setInstalling] = useState(false), built = useRef(false);
  if (installing && build?.running) built.current = true;  // the build started: its end is the one to wait for
  const going = (m: Needed) => dl?.find(d => d.state === 'downloading' && d.filename === m.name && MODELS + d.folder === m.where);
  const ended = dl?.filter(d => d.state === 'done' && items.some(m => m.name === d.filename)).length ?? 0;
  useEffect(() => { if (ended) changed(); }, [ended]);  // eslint-disable-line react-hooks/exhaustive-deps
  const packs = items.filter(isPack).length;
  useWhileStarting(installing && built.current && build?.running === false, packs, changed, () => { setInstalling(false); built.current = false; });

  const get = (m: Needed) => void download(m.url, m.where.slice(MODELS.length), m.name);
  const install = async (m: Needed) => {
    const engine = m.where === ENGINE;
    if (!await ask(engine
      ? { title: 'Update the engine?', message: "Updating the engine rebuilds it with this version of ComfyShelf's nodes and restarts it. Any running job will be cancelled.", action: 'Update' }
      : { title: `Install ${m.name}?`, message: 'Installing a node pack restarts the engine. Any running job will be cancelled.', action: 'Install' })) return;
    try { built.current = false; setInstalling(true); await installPacks(engine ? [] : [m.url]); } catch (e) { setInstalling(false); toastError(e); }
  };
  const action = (m: Needed) => {
    if (isPack(m) && !m.url && m.where !== ENGINE) return null;  // a node no known pack has: nothing to press
    if (isPack(m)) return <Button size="xs" tone="primary" loading={installing} aria-busy={installing || undefined} onClick={() => install(m)}>
      {m.where === ENGINE ? 'Update the engine' : 'Install'}</Button>;
    return m.where.startsWith(MODELS) ? <GetFile url={m.url} folder={m.where.slice(MODELS.length)} file={m.name} /> : null;
  };
  const waiting = items.filter(m => !isPack(m) && m.where.startsWith(MODELS) && !going(m));
  if (!root) return <MissingNotice items={items} blocking={blocking} note="Root can add these files." />;
  return <MissingNotice items={items} blocking={blocking} action={action}
    all={waiting.length > 1 ? <Button size="xs" onClick={() => waiting.forEach(get)}>Download all</Button> : undefined} />;
}

/** After an install's build ends, the engine restarts with the pack: the needs are read again when it answers again
 * (engine.back), until fewer packs are missing, or a minute passes. */
function useWhileStarting(on: boolean, packs: number, changed: () => void, done: () => void) {
  const before = useRef(packs);
  useEffect(() => {
    if (!on) { before.current = packs; return; }
    if (packs < before.current) { done(); return; }
    const stop = onEvent(['engine.back', 'build.changed', 'stream.back'], () => changed()), asked = whileDown(changed);
    changed();  // it may be back already
    const t = setTimeout(done, 60_000);
    return () => { stop(); asked(); clearTimeout(t); };
  }, [on, packs]);  // eslint-disable-line react-hooks/exhaustive-deps
}
