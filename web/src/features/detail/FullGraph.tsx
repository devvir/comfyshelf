// The full graph (API format) of an image or a job, read only when opened: the side panel's last section, and a job's
// details in the Queue tab.
import { useState } from 'react';
import { client, ok } from '../../api/client';
import { IconButton, TextBlock, copy, toastError } from '../../ui';
import s from './DetailPanel.module.css';

/** image: an image's id; job: a queued (or running, or just done) job's id. nodes: how many, when known. */
export function FullGraph({ image, job, nodes }: { image?: number; job?: string; nodes?: number }) {
  const [text, setText] = useState<string | null>(null);
  const load = () => image != null
    ? ok(client.GET('/api/images/{iid}/graph', { params: { path: { iid: image } } }))
    : ok(client.GET('/api/queue/{pid}/graph', { params: { path: { pid: job! } } }));
  const [got, setGot] = useState<string | null>(null);  // the graph as read, for copying
  const read = async () => got ?? await load().then(g => { const t = JSON.stringify(g, null, 1); setGot(t); return t; });
  return <details className={s.graph} onToggle={async e => {
    if (!(e.currentTarget as HTMLDetailsElement).open || text !== null) return;
    setText('Loading…');
    try { setText(await read()); } catch (err) { setText(String(err)); }
  }}><summary>Full graph{nodes != null ? ` (${nodes} nodes)` : ''}
    <IconButton icon="copy" iconSize={14} size="sm" label="Copy graph" className={s.copy}
      onClick={async e => { e.preventDefault(); e.stopPropagation(); try { await copy(await read(), 'Graph'); } catch (err) { toastError(err); } }} />
  </summary><TextBlock maxHeight="50vh">{text}</TextBlock></details>;
}
