// One picture over the whole screen, with zoom and pan (a video plays). Esc, Back or its Close button returns to what was under it.
import { Dialog } from './Dialog';
import { Zoomable } from './Zoomable';
import s from './FullView.module.css';

export function FullView({ src, title, video, onClose }: { src: string; title: React.ReactNode; video?: boolean; onClose: () => void }) {
  return <Dialog opened onClose={onClose} onTop fullScreen flush title={title}>
    <div className={s.stage}><Zoomable src={src} video={video} className={s.img} imgStyle={{ maxHeight: '100%' }} /></div>
  </Dialog>;
}
