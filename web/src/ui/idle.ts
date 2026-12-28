// Nothing done for a moment: no pointer moved, nothing pressed, no key. What is shown full screen puts its buttons
// away then, as any player does, and brings them back at the first move.
import { useEffect, useState } from 'react';

const STIRS = ['pointermove', 'pointerdown', 'keydown', 'wheel', 'touchstart'] as const;

/** Whether nothing was done for `ms`, while `on`. Not while the pointer rests on what `keep` matches (the buttons
 *  themselves: they do not go from under the pointer that is about to press them). */
export function useIdle(on: boolean, ms = 2500, keep = '[data-ztools], [data-nozoom], [role="menu"], [role="dialog"]'): boolean {
  const [idle, setIdle] = useState(false);
  useEffect(() => {
    if (!on) { setIdle(false); return; }
    let t: ReturnType<typeof setTimeout> | undefined, over = false;
    const wait = () => { clearTimeout(t); t = setTimeout(() => { if (!over) setIdle(true); }, ms); };
    const stir = (e: Event) => {
      if (e.type === 'pointermove' || e.type === 'pointerdown') over = (e as PointerEvent).pointerType === 'mouse' && !!(e.target as Element | null)?.closest?.(keep);
      setIdle(false);
      wait();
    };
    STIRS.forEach(n => window.addEventListener(n, stir, { capture: true, passive: true }));
    wait();
    return () => { clearTimeout(t); STIRS.forEach(n => window.removeEventListener(n, stir, { capture: true })); };
  }, [on, ms, keep]);
  return on && idle;
}
