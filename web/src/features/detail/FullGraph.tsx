// The full graph (API format) of an image or a job, read only when opened: the side panel's last section, and a job's
// details in the Queue tab.
import { useState } from 'react';
import { laidOut } from '../../lib/jsontext';
import { IconButton, TextBlock, copy, toastError } from '../../ui';
import s from './DetailPanel.module.css';

/** image: an image's id; job: a queued (or running, or just done) job's id. nodes: how many, when known. */
export function FullGraph({ image, job, nodes }: { image?: number; job?: string; nodes?: number }) {
  const [text, setText] = useState<string | null>(null);
  // read as text and laid out as is: every value as the engine gets it (a parse would turn 1.0 into 1)
  const load = async () => {
    const r = await fetch(image != null ? `/api/images/${image}/graph` : `/api/queue/${encodeURIComponent(job!)}/graph`);
    if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail || `The graph could not be read (${r.status}).`);
    return laidOut(await r.text());
  };
  const [got, setGot] = useState<string | null>(null);  // the graph as read, for copying
  const read = async () => got ?? await load().then(t => { setGot(t); return t; });
  return <details className={s.graph} onToggle={async e => {
    if (!(e.currentTarget as HTMLDetailsElement).open || text !== null) return;
    setText('Loading…');
    try { setText(await read()); } catch (err) { setText(String(err)); }
  }}><summary>Full graph{nodes != null ? ` (${nodes} nodes)` : ''}
    <IconButton icon="copy" iconSize={14} size="sm" label="Copy graph" className={s.copy}
      onClick={async e => { e.preventDefault(); e.stopPropagation(); try { await copy(await read(), 'Graph'); } catch (err) { toastError(err); } }} />
  </summary><TextBlock maxHeight="50vh">{text}</TextBlock></details>;
}
