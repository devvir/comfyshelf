import { type RefObject, useEffect, useLayoutEffect, useRef, useState } from 'react';

export type MenuItem = { label: string; keys?: string; run: () => void; disabled?: boolean; danger?: boolean } | '-';
export interface MenuAt { x: number; y: number; items: MenuItem[] }

/** A menu at the pointer, kept inside the window. A press anywhere else, or Escape, closes it. from: the button that opened
 * it, which closes it by itself. */
export function Menu({ at, onClose, from }: { at: MenuAt; onClose: () => void; from?: RefObject<HTMLElement | null> }) {
  const box = useRef<HTMLDivElement>(null);
  const [place, setPlace] = useState({ x: at.x, y: at.y });
  useLayoutEffect(() => {
    const el = box.current;
    if (el) setPlace({ x: Math.max(4, Math.min(at.x, innerWidth - el.offsetWidth - 4)), y: Math.max(4, Math.min(at.y, innerHeight - el.offsetHeight - 4)) });
  }, [at]);
  useEffect(() => {
    const away = (ev: Event) => { if (!box.current?.contains(ev.target as Node) && !from?.current?.contains(ev.target as Node)) onClose(); };
    const key = (ev: KeyboardEvent) => { if (ev.key === 'Escape') { ev.stopPropagation(); onClose(); } };
    document.addEventListener('pointerdown', away, true);
    document.addEventListener('keydown', key, true);
    return () => { document.removeEventListener('pointerdown', away, true); document.removeEventListener('keydown', key, true); };
  }, [onClose, from]);
  return (
    <div ref={box} className="reel-menu reel-menu-at" role="menu" style={{ left: place.x, top: place.y }}>
      {at.items.map((x, i) => (x === '-' ? <hr key={i} /> : (
        <button key={i} type="button" role="menuitem" disabled={x.disabled} className={x.danger ? 'reel-danger' : undefined} onClick={() => { onClose(); x.run(); }}>
          {x.label}{x.keys && <kbd aria-hidden="true">{x.keys}</kbd>}
        </button>
      )))}
    </div>
  );
}
