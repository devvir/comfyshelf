// A tab's page: a sticky toolbar over the content. flush: the content fills the rest, edge to edge (a canvas).
// strip: a row under the toolbar (document tabs). keep: a name under which the page keeps where it was scrolled
// to, so going to another tab and back finds it there again.
import { useLayoutEffect, useRef } from 'react';
import { Group } from '@mantine/core';
import s from './TabView.module.css';

const scrolled = new Map<string, number>();

/** Back where it was: once the content is tall enough (it may still be arriving), unless the person scrolls first. */
function useKeptScroll(el: React.RefObject<HTMLDivElement | null>, keep?: string) {
  useLayoutEffect(() => {
    const box = el.current;
    if (!keep || !box) return;
    const want = scrolled.get(keep) ?? 0;
    let settled = want === 0;
    const place = () => { if (!settled && box.scrollHeight - box.clientHeight >= want) { box.scrollTop = want; settled = true; } };
    place();
    const grow = new ResizeObserver(place);
    if (box.firstElementChild) Array.from(box.children).forEach(c => grow.observe(c));
    const moved = () => { if (settled) scrolled.set(keep, box.scrollTop); };
    const touched = () => { settled = true; };
    box.addEventListener('scroll', moved, { passive: true });
    box.addEventListener('wheel', touched, { passive: true });
    box.addEventListener('pointerdown', touched);
    const give_up = setTimeout(() => { settled = true; }, 5000);
    return () => { grow.disconnect(); clearTimeout(give_up); box.removeEventListener('scroll', moved); box.removeEventListener('wheel', touched); box.removeEventListener('pointerdown', touched); };
  }, [el, keep]);
}

export function TabView({ tools, children, flush, strip, keep }: { tools: React.ReactNode; children: React.ReactNode; flush?: boolean; strip?: React.ReactNode; keep?: string }) {
  const box = useRef<HTMLDivElement>(null);
  useKeptScroll(box, keep);
  return <div ref={box} className={flush ? s.flushView : s.view}><Group className={s.tools} gap="md" wrap="nowrap">{tools}</Group>{strip}
    <div className={flush ? s.flushBody : s.body}>{children}</div></div>;
}
