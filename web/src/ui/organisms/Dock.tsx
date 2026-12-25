// A panel docked along the bottom of the page, over what is under it (nothing moves). Its pages are picked by the
// row along its top; its top edge resizes it. Its height is a share of the window's, kept by the caller.
// The page under it stays usable (its keys are its own), but Esc and Back close the panel first: it is on top.
import { useEffect } from 'react';
import { useBackCloses } from '../../lib/back';
import { IconButton, Resizer, Segmented, clamp } from '../atoms';
import { overlayOpen } from './overlay';
import s from './Dock.module.css';

export interface DockPage { id: string; label: string }

/** height: % of the window's height (15 to 90); onHeight: the new one, as the user drags. */
export function Dock({ label, pages, page, onPage, onClose, height, onHeight, reset = 50, children }: {
  label: string; pages: DockPage[]; page: string; onPage: (id: string) => void; onClose: () => void;
  height: number; onHeight: (h: number) => void; reset?: number; children: React.ReactNode }) {
  useBackCloses(true, onClose);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented || overlayOpen()) return;  // a window over it: Esc is the window's
      e.preventDefault(); e.stopPropagation(); onClose();
    };
    window.addEventListener('keydown', esc, true);
    return () => window.removeEventListener('keydown', esc, true);
  }, [onClose]);
  const px = () => height * window.innerHeight / 100;
  return <section className={s.dock} style={{ height: `${clamp(height, 15, 90)}%` }} aria-label={label}>
    <Resizer axis="y" sign={-1} label={`Resize ${label.toLowerCase()}`} get={px} reset={reset * window.innerHeight / 100}
      set={v => onHeight(clamp(100 * v / window.innerHeight, 15, 90))} className={s.edge} />
    <header className={s.head}>
      {pages.length > 1 ? <Segmented size="xs" data={pages.map(p => [p.id, p.label] as [string, string])} value={page} onChange={onPage} aria-label={label} />
        : <span className={s.title}>{pages[0]?.label}</span>}
      <span className={s.space} />
      <IconButton icon="close" label="Close" size={28} onClick={onClose} />
    </header>
    <div className={s.body}>{children}</div>
  </section>;
}
