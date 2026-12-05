// The Gallery tab: the filters (a column with a handle to size it; on a phone a sheet, opened from the toolbar),
// and the images.
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { Resizer, SideSheet, clamp, usePhone } from '../../ui';
import { Sidebar } from './Sidebar';
import { GalleryView } from './GalleryView';

export function GalleryPage() {
  const side = useUi(u => u.side), set = useUi(u => u.set), phone = usePhone();
  const filters = useSession(x => x.filters);
  if (phone) return <>
    <SideSheet opened={filters} onClose={() => useSession.getState().set({ filters: false })} title="Filters"><Sidebar /></SideSheet>
    <GalleryView />
  </>;
  return <>
    <div style={{ width: side, flex: 'none', height: '100%' }}><Sidebar /></div>
    <Resizer label="Resize filters" get={() => side} set={w => set({ side: clamp(w, 200, 720) })} reset={300} sign={1} />
    <GalleryView />
  </>;
}
