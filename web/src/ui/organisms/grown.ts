// A long list shown a part at a time: the first rows at once, the next ones as the end comes into view. A list of
// thousands of rows (each with fields of its own) then opens as fast as a short one. Put `more` on an element
// after the last row shown, while there is more.
import { useCallback, useEffect, useRef, useState } from 'react';

export function useGrown(total: number, step = 100): { shown: number; more: (el: Element | null) => void } {
  const [shown, setShown] = useState(step);
  useEffect(() => { setShown(n => Math.max(step, Math.min(n, total))); }, [total, step]);  // a shorter list: back to its size
  const io = useRef<IntersectionObserver | null>(null);
  const more = useCallback((el: Element | null) => {
    io.current?.disconnect();
    if (!el || typeof IntersectionObserver === 'undefined') return;
    io.current = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) setShown(n => n + step); }, { rootMargin: '600px' });
    io.current.observe(el);
  }, [step]);
  useEffect(() => () => io.current?.disconnect(), []);
  return { shown: Math.min(shown, total), more };
}
