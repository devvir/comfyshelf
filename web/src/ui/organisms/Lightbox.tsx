// One picture of a list, large, in a window over the one it was opened from: the previous and next ones by the
// buttons on its sides, the arrow keys or a swipe; zoom and pan on the picture; what to say about it beside it.
import { useEffect, useRef } from 'react';
import { IconButton } from '../atoms';
import { usePhone } from '../phone';
import { Dialog } from './Dialog';
import { Zoomable } from './Zoomable';
import s from './Lightbox.module.css';

export function Lightbox({ title, count, index, onIndex, onClose, src, thumb, side }: {
  title: React.ReactNode; count: number; index: number; onIndex: (i: number) => void; onClose: () => void;
  src: string; thumb?: string | null; side?: React.ReactNode }) {
  const phone = usePhone();
  const go = (by: number) => onIndex((index + by + count) % count);
  const keys = useRef<(e: KeyboardEvent) => void>(() => {});
  keys.current = e => {
    // Esc closes this window, wherever the focus is (the picture just shown replaced what held it), and only this one:
    // seen first (the listener is on the way down), and kept from the window under it
    if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); onClose(); return; }
    if ((e.target as Element).closest?.('input, textarea, [contenteditable]') || count < 2) return;
    if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); go(1); }
  };
  useEffect(() => { const h = (e: KeyboardEvent) => keys.current(e); window.addEventListener('keydown', h, true); return () => window.removeEventListener('keydown', h, true); }, []);
  const button = (to: 'prev' | 'next') => <IconButton icon={to} tone="default" size={36} label={to === 'prev' ? 'Previous' : 'Next'} keys={to === 'prev' ? '←' : '→'} onClick={() => go(to === 'prev' ? -1 : 1)} />;
  return <Dialog opened onClose={onClose} onTop size="min(1400px, 96vw)" title={title} subtitle={count > 1 ? `${index + 1} of ${count}` : undefined}>
    <div className={s.body}>
      <div className={s.stage}>
        <Zoomable key={src} src={src} placeholder={thumb} className={s.img} onSwipe={to => go(to === 'left' ? 1 : -1)} docked={phone}>
          {count > 1 && <><span className={s.prev}>{button('prev')}</span><span className={s.next}>{button('next')}</span></>}
        </Zoomable>
      </div>
      {side && <div className={s.side}>{side}</div>}
    </div>
  </Dialog>;
}
