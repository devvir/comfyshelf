// A box showing images under the shared zoom and pan: the images fill it (contained), stacked.
import type { ReactNode } from 'react';
import type { SharedView } from './view';
import s from './Compare.module.css';

export function Pane({ view, label, children, className }: { view: SharedView; label?: ReactNode; children: ReactNode; className?: string }) {
  return <div className={`${s.pane} ${className ?? ''}`} {...view.bind} data-zoomed={view.view.s > 1 || undefined}>
    <div className={s.layer} style={view.style}>{children}</div>
    {label && <div className={s.label}>{label}</div>}
  </div>;
}

/** An image, contained in its pane. */
export const Img = ({ src, alt, style }: { src: string; alt: string; style?: React.CSSProperties }) =>
  <img className={s.img} src={src} alt={alt} draggable={false} style={style} />;
