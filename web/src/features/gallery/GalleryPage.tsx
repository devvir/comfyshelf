// The Gallery tab: the filters, a handle to size them, the images.
import { useUi } from '../../store/ui';
import { Resizer, clamp } from '../../components/Resizer';
import { Sidebar } from './Sidebar';
import { GalleryView } from './GalleryView';

export function GalleryPage() {
  const side = useUi(u => u.side), set = useUi(u => u.set);
  return <>
    <div style={{ width: side, flex: 'none', height: '100%' }}><Sidebar /></div>
    <Resizer label="Resize filters" get={() => side} set={w => set({ side: clamp(w, 200, 720) })} reset={300} sign={1} />
    <GalleryView />
  </>;
}
