import { useStatus } from '../../api/queries';
import type { TabDef } from '../../app/tabs';
import { count } from '../../lib/format';
import { Count, Tip } from '../../ui';
import { QueueView } from './QueueView';

/** ComfyUI's queue: how many jobs wait or run (or that it's offline). */
function QueueCount() {
  const { data: st } = useStatus();
  if (!st) return null;
  if (!st.ok) return <Tip label={st.error || 'ComfyUI offline'}><Count off>offline</Count></Tip>;
  const q = st.running + st.pending;
  return q ? <Tip label={`${q.toLocaleString()} queued${st.failed_24h ? ` · ${st.failed_24h} failed today` : ''}`}>
    <Count>{count(q)}</Count></Tip> : null;
}

export const tab: TabDef = { id: 'queue', label: 'Queue', icon: 'queue', order: 20, View: QueueView, Badge: QueueCount };
