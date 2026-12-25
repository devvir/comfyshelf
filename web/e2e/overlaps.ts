// What lies on what, on a phone: every control in view must take a tap over its whole face, and no two texts or
// controls may be drawn over each other. overlaps(page) lists what breaks that, in words; an empty list is a page
// where nothing covers anything.
import type { Page } from '@playwright/test';

export const overlaps = (page: Page) => page.evaluate(async () => {
  const CONTROL = 'button, a[href], input:not([type=hidden]), select, textarea, summary, [role=button], [role=slider], [role=tab], [role=menuitem], [role=option], [role=checkbox], [role=switch], [role=separator]';
  type Box = { left: number; top: number; right: number; bottom: number };
  const name = (e: Element) => {
    const said = e.getAttribute('aria-label') || (e as HTMLElement).title || e.getAttribute('placeholder') || (e.textContent ?? '').trim().replace(/\s+/g, ' ');
    return `${e.getAttribute('role') ?? e.tagName.toLowerCase()} "${said.slice(0, 40)}"`;
  };
  const scrolls = (e: Element) => { const c = getComputedStyle(e); return /(auto|scroll|hidden|clip)/.test(c.overflowX + c.overflowY); };
  const parents = (e: Element) => { const out: Element[] = [e]; for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) out.push(p); return out; };
  /** What shows of a box: cut by the window and by every parent that cuts what does not fit it. */
  const cut = (e: Element, r: Box): Box | null => {
    const b = { left: Math.max(0, r.left), top: Math.max(0, r.top), right: Math.min(innerWidth, r.right), bottom: Math.min(innerHeight, r.bottom) };
    if (getComputedStyle(e).position !== 'fixed') for (const p of parents(e)) {
      if (scrolls(p)) { const q = p.getBoundingClientRect(); b.left = Math.max(b.left, q.left); b.top = Math.max(b.top, q.top); b.right = Math.min(b.right, q.right); b.bottom = Math.min(b.bottom, q.bottom); }
      if (getComputedStyle(p).position === 'fixed') break;
    }
    return b.right - b.left > 3 && b.bottom - b.top > 3 ? b : null;
  };
  const seen = (e: Element) => (e as HTMLElement).checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !e.closest('[inert]');
  /** What stays in view while the rest scrolls (a window's header, a toolbar), or lies over the page: a layer of its own. */
  const layer = (e: Element) => parents(e).find(p => /sticky|fixed/.test(getComputedStyle(p).position)) ?? null;
  /** A control and the label around it are one; so are a control and what is drawn inside it. */
  const one = (a: Element, b: Element) => a.contains(b) || b.contains(a) || ['label', '.mantine-Input-wrapper'].some(q => !!a.closest(q) && a.closest(q) === b.closest(q));  // (a number field and its steppers)
  /** The nearest thing that scrolls around it (null: it stays where it is). */
  const scroller = (e: Element) => parents(e).slice(1).find(p => (p.scrollHeight > p.clientHeight + 2 && /(auto|scroll)/.test(getComputedStyle(p).overflowY)) || (p.scrollWidth > p.clientWidth + 2 && /(auto|scroll)/.test(getComputedStyle(p).overflowX))) ?? null;
  const still = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  const out = new Set<string>();

  // 1. a tap: at the middle and near the four corners, the control itself is on top
  const controls = [...document.querySelectorAll(CONTROL)].filter(e => seen(e) && !(e as HTMLInputElement).disabled && getComputedStyle(e).pointerEvents !== 'none');
  const under = (e: Element): string | null => {
    const r = e.getBoundingClientRect(), b = r.width > 3 && r.height > 3 ? cut(e, r) : null;
    if (!b) return null;
    for (const [fx, fy] of [[.5, .5], [.15, .2], [.85, .2], [.15, .8], [.85, .8]]) {
      const top = document.elementFromPoint(b.left + (b.right - b.left) * fx, b.top + (b.bottom - b.top) * fy);
      if (!top || one(e, top) || top.closest(CONTROL)?.contains(e) || e.closest('[role=option]')?.contains(top)) continue;
      return name(top.closest(CONTROL) ?? top);
    }
    return null;
  };
  /** The points of a control that no scrolling brings clear: one larger than the room between a toolbar and a bar is
   *  seen a part at a time, and that is fine; one that ends under something at the end of the list is not. */
  const never = async (e: Element): Promise<string | null> => {
    let left = [[.5, .5], [.15, .2], [.85, .2], [.15, .8], [.85, .8]], by: string | null = null;
    for (const block of ['center', 'end', 'start', 'nearest'] as const) {
      e.scrollIntoView({ block, inline: 'nearest' }); await still();
      const r = e.getBoundingClientRect(), b = cut(e, r);
      if (!b) { if (!e.isConnected || !r.width) return null; continue; }
      left = left.filter(([fx, fy]) => {
        const x = r.left + r.width * fx, y = r.top + r.height * fy;
        if (x <= b.left || x >= b.right || y <= b.top || y >= b.bottom) return true;
        const top = document.elementFromPoint(x, y);
        if (!top || one(e, top) || top.closest(CONTROL)?.contains(e) || e.closest('[role=option]')?.contains(top)) return false;
        by = name(top.closest(CONTROL) ?? top);
        return true;
      });
      if (!left.length) return null;
    }
    return by;
  };
  const modal = [...document.querySelectorAll('[role=dialog], [role=menu]')].filter(seen).pop();  // a window or a menu open: what is behind it is meant to be
  const panel = document.querySelector('aside[aria-label=Details][data-full] > :has([data-viewer])') ?? document.querySelector('aside[aria-label=Details]');  // over the whole screen on a phone
  const within = modal ?? panel ?? document.body;
  const at = [...within.querySelectorAll('*'), within].filter(e => e.scrollTop || e.scrollLeft).map(e => [e, e.scrollTop, e.scrollLeft] as const), moved = new Set<Element>();
  for (const e of controls.filter(x => within.contains(x))) {
    let by = under(e);
    if (by && scroller(e)) { parents(e).forEach(p => moved.add(p)); by = await never(e); }  // it can be scrolled clear: nothing is lost
    if (by) out.add(`${name(e)} is under ${by}`);
  }

  for (const e of moved) { e.scrollTop = 0; e.scrollLeft = 0; }
  for (const [e, top, left] of at) { e.scrollTop = top; e.scrollLeft = left; }
  await still();

  // 2. drawn over each other: texts and controls that move together (the same scroller), or do not move at all
  const boxes: { e: Element; b: Box; home: Element | null }[] = [];
  for (const e of controls.filter(x => within.contains(x) && !x.querySelector(CONTROL))) { const b = cut(e, e.getBoundingClientRect()); if (b) boxes.push({ e, b, home: scroller(e) }); }
  const walk = document.createTreeWalker(within, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const e = n.parentElement!;
    if (!n.textContent!.trim() || !seen(e) || e.closest(CONTROL) || e.closest('svg, style, script')) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    for (const r of range.getClientRects()) { const b = cut(e, r); if (b) boxes.push({ e, b, home: scroller(e) }); }
  }
  const video = [...within.querySelectorAll('video[controls]')].filter(seen);  // a video's own controls: its lower part, and as wide as it is
  for (const v of video) { const r = v.getBoundingClientRect(); boxes.push({ e: v, b: { left: r.left, right: r.right, top: r.bottom - 84, bottom: r.bottom }, home: null }); }
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const { e: a, b: x, home: h } = boxes[i], { e: c, b: y, home: k } = boxes[j];
    if (h !== k || one(a, c) || layer(a) !== layer(c)) continue;
    const w = Math.min(x.right, y.right) - Math.max(x.left, y.left), t = Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top);
    if (w > 3 && t > 3) out.add(`${name(a)} and ${name(c)} overlap by ${Math.round(w)}×${Math.round(t)}`);
  }

  // 3. nothing past the window's edge: a control cut off has no way to be tapped
  for (const e of controls.filter(x => within.contains(x) && !scroller(x))) {
    const r = e.getBoundingClientRect();
    if (r.width > 3 && (r.right > innerWidth + 2 || r.left < -2)) out.add(`${name(e)} is cut by the window's edge`);
  }
  return [...out];
});
