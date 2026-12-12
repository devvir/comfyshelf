// Is something open over the page (a window, a question, a drawer, a full-screen view)? While one is, the page's
// own keys stay quiet: Delete, the stars, Space and Esc belong to what is on top. Each of them says so while it
// is open (useOverlay); the key that closes one is still that one's, not also the page's.
import { useEffect } from 'react';
import { useBackCloses } from '../../lib/back';
let open = 0;
let question = false;

/** A question is open (Confirm says so): keys elsewhere leave Esc and Enter to it. */
export const asking = (): boolean => question;
export function setAsking(v: boolean): void { question = v; }

const NOOP = () => {};

/** Counted as open over the page while `opened` (Dialog, Drawer and SideSheet do; a view of its own calls it).
 * onClose: how the browser's Back closes it (lib/back.ts); without one, Back leaves it alone. */
export function useOverlay(opened = true, onClose?: () => void): void {
  useBackCloses(opened && !!onClose, onClose ?? NOOP);
  useEffect(() => {
    if (!opened) return;
    open++;
    return () => { open--; };
  }, [opened]);
}

export const overlayOpen = (): boolean => asking() || open > 0;
