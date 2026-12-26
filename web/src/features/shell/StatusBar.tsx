// The status bar along the bottom, on every tab: what is happening (left), the machine and the logs (right). Its
// items are found by file name (app/status.ts). On a phone it is one line, what is happening and the live preview's
// button: a tap on the line opens the status page, where every item is.
import { useJobs } from '../../api/queries';
import { statusItems } from '../../app/status';
import { useSession } from '../../store/session';
import { usePhone } from '../../ui';
import { useJobToasts } from './jobs';
import s from './StatusBar.module.css';

export function StatusBar() {
  useJobToasts(useJobs().data);  // here, once: the bar is always there
  const phone = usePhone(), items = statusItems.use();
  if (phone) return <div className={s.bar} data-line>
    <button type="button" className={s.line} aria-label="Status" onClick={() => {
      const { log, set } = useSession.getState(); set({ log: log ? '' : 'status' });
    }}>
      {items.filter(i => i.phone === 'line').map(i => <i.View key={i.id} />)}<span className={s.more} aria-hidden>▴</span>
    </button>
    {items.filter(i => i.phone === 'button').map(i => <i.View key={i.id} />)}
  </div>;
  return <footer className={s.bar} aria-label="Status">
    {items.filter(i => i.side === 'start').map(i => <i.View key={i.id} />)}
    <span className={s.space} />
    {items.filter(i => i.side === 'end').map(i => <i.View key={i.id} />)}
  </footer>;
}

/** Every item of the bar, one under the other: a phone's status page. */
export function StatusPage() {
  return <div className={s.page} data-page>{statusItems.use().filter(i => i.phone !== 'off' && i.phone !== 'button').map(i => <i.View key={i.id} />)}</div>;
}
