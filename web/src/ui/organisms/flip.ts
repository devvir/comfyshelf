// Rows that change places slide from where they were to where they are, and the one that rose the most glows
// briefly, so a reorder (a new image putting its row first) is seen as it happens. Rows are the elements under
// the container marked data-flip="<a key of their own>". Nothing moves for someone who asked for less motion.
import { useLayoutEffect, useRef } from 'react';

const still = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

export function useFlip(root: React.RefObject<HTMLElement | null>) {
  const was = useRef(new Map<string, number>());
  useLayoutEffect(() => {
    const box = root.current;
    if (!box) return;
    const top0 = box.getBoundingClientRect().top;
    const rows = [...box.querySelectorAll<HTMLElement>('[data-flip]')];
    const now = new Map(rows.map(e => [e.dataset.flip!, e.getBoundingClientRect().top - top0]));
    const before = was.current;
    was.current = now;
    const kept = (m: Map<string, number>, other: Map<string, number>) => [...m.keys()].filter(k => other.has(k)).join('\u0000');
    if (!before.size || still() || kept(before, now) === kept(now, before)) return;  // the first look, or nothing changed places
    const oldAt = new Map([...before.keys()].filter(k => now.has(k)).map((k, i) => [k, i]));
    let rose: HTMLElement | null = null, most = 0;
    [...now.keys()].filter(k => before.has(k)).forEach((k, i) => {
      const e = rows.find(r => r.dataset.flip === k)!, dy = before.get(k)! - now.get(k)!;
      if (Math.abs(dy) >= 1) e.animate?.([{ transform: `translateY(${dy}px)` }, { transform: 'none' }], { duration: 400, easing: 'cubic-bezier(.2,.8,.2,1)' });
      const up = oldAt.get(k)! - i;
      if (up > most) { most = up; rose = e; }
    });
    (rose as HTMLElement | null)?.animate?.([{ backgroundColor: 'rgba(255, 176, 32, .22)' }, { backgroundColor: 'rgba(255, 176, 32, 0)' }], { duration: 1400, easing: 'ease-out' });
  });
}
