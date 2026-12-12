// The clean view (made for a phone): the gallery's images one per screen and nothing else, swiped up and down like a
// feed. A pinch out in the gallery (or Full screen in its toolbar) opens it at the current image; a pinch in, or the
// × in the corner (a tap shows it), goes back to the gallery at the image last seen.
import { useEffect, useRef, useState } from 'react';
import type { Card } from '../../api/types';
import { light } from '../../lib/format';
import { onPinch } from '../../lib/pinch';
import { session, useSession } from '../../store/session';
import { IconButton, useOverlay } from '../../ui';
import { useFrame } from '../preview/frames';
import { turnPage } from './Toolbar';
import { scrollToCard } from './nav';
import { galleryItems } from './useGallery';
import s from './Clean.module.css';

const close = () => {
  const i = galleryItems().findIndex(x => x.id === session().current);
  session().set({ clean: false });
  if (i >= 0) requestAnimationFrame(() => scrollToCard(i));
};

function Picture({ it }: { it: Card }) {
  const frame = useFrame(it.making);
  const src = it.making ? frame : light(it.file);  // one per screen: a screen-sized picture, not the whole file
  return src ? <img src={src} alt="" loading="lazy" decoding="async" draggable={false} /> : null;
}

export function Clean({ items, more }: { items: Card[]; more: boolean }) {
  const open = useSession(x => x.clean);
  useOverlay(open, () => session().set({ clean: false }));
  const box = useRef<HTMLDivElement>(null), [shown, setShown] = useState(true);
  useEffect(() => {  // opens at the current image
    if (!open || !box.current) return;
    const i = Math.max(0, items.findIndex(x => x.id === session().current));
    box.current.children[i]?.scrollIntoView({ block: 'start' });
  }, [open]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {  // the image on screen is the current one
    const el = box.current; if (!open || !el) return;
    const io = new IntersectionObserver(es => es.forEach(e => {
      const id = (e.target as HTMLElement).dataset.id;
      if (e.isIntersecting && id) session().set({ current: +id });
    }), { root: el, threshold: 0.6 });
    [...el.children].forEach(c => io.observe(c));
    return () => io.disconnect();
  }, [open, items]);
  useEffect(() => { if (open && box.current) return onPinch(box.current, { in: close }); }, [open]);
  useEffect(() => {  // Esc too, where there is a keyboard
    if (!open) return;
    const k = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.stopPropagation(); close(); } };
    window.addEventListener('keydown', k, true);
    return () => window.removeEventListener('keydown', k, true);
  }, [open]);
  useEffect(() => { if (!shown) return; const t = setTimeout(() => setShown(false), 2500); return () => clearTimeout(t); }, [shown, open]);
  useEffect(() => { if (open) box.current?.scrollTo({ top: 0 }); }, [items]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!open) return null;
  return <div className={s.root} role="dialog" aria-modal="true" aria-label="Full screen" onClick={() => setShown(true)}>
    <div ref={box} className={s.feed}>
      {items.map(it => <div key={it.id} className={s.slide} data-id={it.id}><Picture it={it} /></div>)}
      {more && <div className={s.slide}><button type="button" className={s.next} onClick={() => turnPage(1)}>Next page</button></div>}
    </div>
    <div className={s.close} data-shown={shown || undefined}><IconButton icon="close" label="Leave full screen" tip={false} size="md" onClick={close} /></div>
  </div>;
}
