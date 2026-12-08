// A two-finger pinch on an element: out (the fingers apart) or in (together), said once per gesture.
const OUT = 1.35, IN = 0.75;  // how far the fingers move apart or together, as a share of where they started

export function onPinch(el: HTMLElement, on: { out?: () => void; in?: () => void }): () => void {
  let start = 0, done = false;
  const gap = (t: TouchList) => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);
  const down = (e: TouchEvent) => { if (e.touches.length === 2) { start = gap(e.touches); done = false; } };
  const move = (e: TouchEvent) => {
    if (e.touches.length !== 2 || !start || done) return;
    const r = gap(e.touches) / start;
    if (r > OUT && on.out) { done = true; on.out(); } else if (r < IN && on.in) { done = true; on.in(); }
  };
  const up = (e: TouchEvent) => { if (e.touches.length < 2) start = 0; };
  el.addEventListener('touchstart', down, { passive: true });
  el.addEventListener('touchmove', move, { passive: true });
  el.addEventListener('touchend', up, { passive: true });
  return () => { el.removeEventListener('touchstart', down); el.removeEventListener('touchmove', move); el.removeEventListener('touchend', up); };
}
