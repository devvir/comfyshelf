// A long press with a finger is a right click: whatever has a menu on the right mouse button (a card, a job, the
// picture in the side panel, a tab) shows it under a finger held still for half a second. Handled once, for the page.
//
// The press is sent as the 'contextmenu' event the mouse would have sent, so nothing that listens for a right click
// needs to know about fingers. The lifting finger is nothing: neither a click, nor the mouse press the browser makes of
// it, which would take the focus and close the menu just opened. And the menu event some phones
// send of their own accord after a long press is not a second one. Text fields keep their own long press (selecting
// text), and so does anything marked data-press="own" (a stack unfolds, a tab can be
// dragged: ui/organisms/Sortable.tsx).
export const PRESS_MS = 500, SLACK = 10;  // held this long; a finger that moves this far is scrolling

let held: { x: number; y: number; timer: number; on: Element } | null = null;
const NEVER = -Infinity;  // (not 0: the page's first moments would count as just after a press, and its first click be lost)
let fired = NEVER;  // when a press last became a menu
let lifting = false, lifted = NEVER;  // the finger of that press is still down; when it came up (its tap is not a click)

/** The finger or the button coming up now ends a press or a drag: what the browser makes of it is no click. */
export const liftIsNothing = () => { lifted = performance.now(); };
const justLifted = () => performance.now() - lifted < 350;

const drop = () => { if (held) window.clearTimeout(held.timer); held = null; };
const own = (el: Element) => !!el.closest('input, textarea, select, [contenteditable], [data-press="own"], .react-flow');

export function longPressIsRightClick(): () => void {
  const down = (e: PointerEvent) => {
    drop(); lifting = false;
    const on = e.target;
    if (e.pointerType === 'mouse' || !e.isPrimary || !(on instanceof Element) || own(on)) return;
    const x = e.clientX, y = e.clientY;
    held = { x, y, on, timer: window.setTimeout(() => {
      held = null;
      if (!on.isConnected) return;
      const menu = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: x, clientY: y, button: 2 });
      if (!on.dispatchEvent(menu)) { fired = performance.now(); lifting = true; }  // taken (its default prevented): something showed a menu
    }, PRESS_MS) };
  };
  const move = (e: PointerEvent) => { if (held && Math.hypot(e.clientX - held.x, e.clientY - held.y) > SLACK) drop(); };
  const recent = () => performance.now() - fired < 800;
  const up = () => { drop(); if (lifting) { lifting = false; liftIsNothing(); } };
  const end = (e: TouchEvent) => { if (justLifted() && e.cancelable) e.preventDefault(); };  // (no mouse events follow)
  const click = (e: MouseEvent) => { if (justLifted()) { e.stopPropagation(); e.preventDefault(); lifted = NEVER; } };  // the finger lifting
  const native = (e: MouseEvent) => {  // the phone's own menu event: before ours, it is the press (ours is dropped); after ours, it is nothing
    if (!e.isTrusted) return;
    if (recent()) { e.stopPropagation(); e.preventDefault(); } else if (held) { drop(); fired = performance.now(); lifting = true; }
  };
  const opts = { capture: true } as const;
  window.addEventListener('pointerdown', down, opts);
  window.addEventListener('pointermove', move, opts);
  window.addEventListener('pointerup', up, opts);
  window.addEventListener('pointercancel', up, opts);
  window.addEventListener('touchend', end, { capture: true, passive: false });
  window.addEventListener('click', click, opts);
  window.addEventListener('contextmenu', native, opts);
  return () => {
    drop();
    window.removeEventListener('pointerdown', down, opts); window.removeEventListener('pointermove', move, opts);
    window.removeEventListener('pointerup', up, opts); window.removeEventListener('pointercancel', up, opts);
    window.removeEventListener('touchend', end, opts); window.removeEventListener('click', click, opts); window.removeEventListener('contextmenu', native, opts);
  };
}
