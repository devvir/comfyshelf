import { useCallback, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Button } from './Button';
import type { IconName } from './icons';
import { Menu, type MenuAt, type MenuItem } from './Menu';

/** A button that opens a menu under it. What the menu holds is asked as it opens. It is drawn over the whole editor, not
 * inside whatever the button is in. */
export function MenuButton({ icon, tip, items, children }: { icon?: IconName; tip: string; items: () => MenuItem[]; children?: string }) {
  const anchor = useRef<HTMLSpanElement>(null);
  const [at, setAt] = useState<MenuAt | null>(null);
  const close = useCallback(() => setAt(null), []);
  const open = () => {
    const r = anchor.current!.getBoundingClientRect();
    setAt({ x: r.left, y: r.bottom + 2, items: items() });
  };
  return (
    <span className="reel-menu-anchor" ref={anchor}>
      <Button icon={icon} tip={tip} active={!!at} onClick={() => (at ? close() : open())}>{children}</Button>
      {at && createPortal(<Menu at={at} onClose={close} from={anchor} />, anchor.current!.closest('.reel') ?? document.body)}
    </span>
  );
}
