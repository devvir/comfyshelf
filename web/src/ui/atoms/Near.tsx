// What is drawn only near the screen: a long list keeps a light stand-in for each item far from view, of the size
// the item will have, and draws the item itself once it comes within a screen or so of the scrolled view. The page
// is as long as with every item drawn (the scrollbar and every place stay right), but only the items near the view
// cost anything. An item drawn once and scrolled away again keeps its proportions, so going back moves nothing.
import { useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';

/** How far beyond the scrolled view items are drawn, in views (1.5: a view and a half above it, and below): a quick
 * scroll or a key press finds them there. */
const MARGIN = 1.5;

type Watch = (near: boolean) => void;
const observers = new Map<Element | null, IntersectionObserver>();  // one per scrolled area: every item shares it
const watching = new WeakMap<Element, Watch>();

function observer(root: Element | null): IntersectionObserver {
  let o = observers.get(root);
  if (!o) {
    o = new IntersectionObserver(entries => { for (const e of entries) watching.get(e.target)?.(e.isIntersecting); },
      { root, rootMargin: `${MARGIN * 100}%` });
    observers.set(root, o);
  }
  return o;
}

/** Whether an element is within MARGIN of its scrolled area's view (read once, before the first paint). */
function nearNow(el: Element, root: Element | null): boolean {
  const r = el.getBoundingClientRect(), v = root?.getBoundingClientRect() ?? { top: 0, left: 0, bottom: innerHeight, right: innerWidth };
  const dy = (v.bottom - v.top) * MARGIN, dx = (v.right - v.left) * MARGIN;
  return r.bottom >= v.top - dy && r.top <= v.bottom + dy && r.right >= v.left - dx && r.left <= v.right + dx;
}

/** The proportions each item had when last drawn (width / height), by its id: its stand-in keeps them. */
const shapes = new Map<string, number>();

export interface NearProps {
  /** The item's own id: what it looked like is kept by it. */
  id: string;
  /** The stand-in, drawn while far from view: as big as the item will be. */
  away: ReactNode;
  /** Drawn whatever the scroll (the current item: the keyboard's focus is on it). */
  keep?: boolean;
  className?: string;
  style?: CSSProperties;
  children: () => ReactNode;
}

/** The area scrolled: the nearest one marked data-scroll, else the window. */
const scroller = (el: Element) => el.closest('[data-scroll]');

export function Near({ id, away, keep = false, className, style, children }: NearProps) {
  const el = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  useLayoutEffect(() => {
    const node = el.current!, root = scroller(node), o = observer(root);
    setNear(nearNow(node, root));
    watching.set(node, n => {
      if (!n) { const r = node.getBoundingClientRect(); if (r.width && r.height) shapes.set(id, r.width / r.height); }  // as it was drawn
      setNear(n);
    });
    o.observe(node);
    return () => { o.unobserve(node); watching.delete(node); };
  }, [id]);
  const drawn = near || keep, shape = shapes.get(id);
  // far, and drawn before: as it was (data-shaped: the stand-in fills that box rather than sizing it)
  const shaped = !drawn && !!shape;
  return <div ref={el} className={className} data-near={drawn || undefined} data-shaped={shaped || undefined}
    style={shaped ? { ...style, aspectRatio: String(shape) } : style}>{drawn ? children() : away}</div>;
}
