// What a tool needs that the engine lacks (Enhance's detectors, say), added from where it is asked for: model files
// downloaded into their folder, node packs installed. Root's to do; anyone else sees where each comes from.
import { useEffect, useRef, useState } from 'react';
import { useBuild, useDownloads } from '../../api/queries';
import { ask, Button, MissingNotice, ProgressBar, toastError, type Needed } from '../../ui';
import { useAccess } from '../access/AccessGate';
import { download, installPacks } from './actions';

const PACK = 'custom_nodes', MODELS = 'models/';
const isPack = (m: Needed) => m.where === PACK;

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
    if (!await ask({ title: `Install ${m.name}?`, message: 'Installing a node pack restarts the engine. Any running job will be cancelled.', action: 'Install' })) return;
    try { built.current = false; setInstalling(true); await installPacks([m.url]); } catch (e) { setInstalling(false); toastError(e); }
  };
  const action = (m: Needed) => {
    if (isPack(m)) return <Button size="xs" tone="primary" loading={installing} aria-busy={installing || undefined} onClick={() => install(m)}>Install</Button>;
    if (!m.where.startsWith(MODELS)) return null;
    const d = going(m);
    return d ? <ProgressBar w={100} value={d.total ? 100 * d.done / d.total : 0} aria-label={`Downloading ${m.name}`} />
      : <Button size="xs" tone="primary" onClick={() => get(m)}>Download</Button>;
  };
  const waiting = items.filter(m => !isPack(m) && m.where.startsWith(MODELS) && !going(m));
  if (!root) return <MissingNotice items={items} blocking={blocking} note="Root can add these files." />;
  return <MissingNotice items={items} blocking={blocking} action={action}
    all={waiting.length > 1 ? <Button size="xs" onClick={() => waiting.forEach(get)}>Download all</Button> : undefined} />;
}

/** After an install's build ends, the engine restarts with the pack: the needs are read again every few seconds
 * until fewer packs are missing, or a minute passes. */
function useWhileStarting(on: boolean, packs: number, changed: () => void, done: () => void) {
  const before = useRef(packs);
  useEffect(() => {
    if (!on) { before.current = packs; return; }
    if (packs < before.current) { done(); return; }
    let tries = 0;
    const t = setInterval(() => { changed(); if (++tries > 20) { clearInterval(t); done(); } }, 3000);
    return () => clearInterval(t);
  }, [on, packs]);  // eslint-disable-line react-hooks/exhaustive-deps
}
