// One picture over the whole screen, with zoom and pan. Esc, Back or its Close button returns to what was under it.
import { Dialog } from './Dialog';
import { Zoomable } from './Zoomable';
import s from './FullView.module.css';

export function FullView({ src, title, onClose }: { src: string; title: React.ReactNode; onClose: () => void }) {
  return <Dialog opened onClose={onClose} onTop fullScreen flush title={title}>
    <div className={s.stage}><Zoomable src={src} className={s.img} imgStyle={{ maxHeight: '100%' }} /></div>
  </Dialog>;
}
