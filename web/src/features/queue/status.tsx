// The queue in the status bar: whether the engine is up, and what it is doing. A click opens the Queue.
import { useStatus } from '../../api/queries';
import type { StatusDef } from '../../app/status';
import { count, counted } from '../../lib/format';
import { useUi } from '../../store/ui';
import s from '../shell/StatusBar.module.css';

function QueueState() {
  const { data: st } = useStatus();
  if (!st) return null;
  const text = !st.ok ? 'Engine offline' : st.held ? `Waiting for disk space${st.pending ? `, ${count(st.pending)} ${counted(st.pending, 'job')}` : ''}` : st.running ? `${st.running} running${st.pending ? `, ${count(st.pending)} waiting` : ''}`
    : st.pending ? `${count(st.pending)} waiting` : st.adding ? 'Adding jobs' : 'Queue empty';
  return <button type="button" className={`${s.item} ${s.link}`} title={!st.ok ? st.error || undefined : st.held ? st.held : 'Open the queue'}
    onClick={() => useUi.getState().set({ tab: 'queue' })}>
    <span className={s.dot} data-tone={!st.ok || st.held ? 'bad' : st.running ? 'busy' : 'ok'} />{text}
  </button>;
}

export const status: StatusDef[] = [{ id: 'queue', order: 10, side: 'start', View: QueueState, phone: 'line' }];
