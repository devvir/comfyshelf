// The panel along the bottom: the logs (app/logs.ts), and on a phone the status page first. Opened from the
// status bar; its height is kept for this device.
import { logs } from '../../app/logs';
import { useRoot } from '../../app/who';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { Dock, ErrorBoundary, usePhone } from '../../ui';
import { StatusPage } from './StatusBar';

const STATUS_PAGE = { id: 'status', label: 'Status', View: StatusPage };

export function LogDock() {
  const page = useSession(s => s.log), set = useSession(s => s.set);
  const height = useUi(u => u.logh), root = useRoot(), phone = usePhone();
  const pages = [...(phone ? [STATUS_PAGE] : []), ...logs.use().filter(l => !l.root || root)];
  const open = pages.find(p => p.id === page);
  if (!open) return null;
  return <Dock label={phone ? 'Status' : 'Logs'} pages={pages} page={open.id} onPage={id => set({ log: id })} onClose={() => set({ log: '' })}
    height={height} onHeight={h => useUi.getState().set({ logh: h })}>
    <ErrorBoundary key={open.id} name={open.label}><open.View /></ErrorBoundary>
  </Dock>;
}
