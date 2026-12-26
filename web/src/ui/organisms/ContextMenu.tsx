// The one context menu: opened at the cursor (or under a button) with a list of entries; an entry with
// `sub` opens a submenu beside it (hover, click or →), like a file manager's: to the right, or to the left
// without room, moved up as far as it needs to fit; it opens after a short rest on its entry, and while the
// pointer heads for an open submenu the entries it crosses don't take over. Ctrl/Shift+click on an entry, or
// Ctrl/Shift+Enter on it, reaches its action with the modifiers. On a phone, and in a window too short for the menu,
// a submenu opens in the menu's own place instead, with the way back on top, and every level scrolls.
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Menu } from '@mantine/core';
import { create } from 'zustand';
import { useKeysOf } from '../../lib/shortcuts';
import { isPhone } from '../phone';
import s from './ContextMenu.module.css';

export type MenuEvent = { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean };
export type MenuEntry =
  | { id?: string /* the command it is (lib/shortcuts.ts): its keys show beside it, and run it */; label: string; run: (e: MenuEvent) => void; danger?: boolean; on?: boolean; title?: string; disabled?: boolean; keep?: boolean }
  | { id?: string; label: string; sub: MenuEntry[]; title?: string; later?: Promise<MenuEntry[]> }  // later: what sub becomes once it is known (reading() meanwhile), the entry in its place from the start
  | { h: string }
  | '-';

/** An entry whose submenu is still being read: it is there at once, and fills in while the menu is open. */
export const reading = (id: string, label: string, later: Promise<MenuEntry[]>): MenuEntry => ({ id, label, sub: [{ h: 'Reading…' }], later });

const OPEN_DELAY = 220, CLOSE_DELAY = 150;  // ms: passing over an entry doesn't open its submenu

const hasSub = (entries: MenuEntry[]) => entries.some(e => typeof e === 'object' && 'sub' in e);
/** A list scrolls only if no entry has a submenu: a scrolling list would keep its submenus inside it, on top of it. */
const scroll = (entries: MenuEntry[]) => hasSub(entries) ? undefined : SCROLL;
const SCROLL = { maxHeight: '70vh', overflowY: 'auto' as const };
const EDGE = 4, GAP = 2;  // px: from the window's edges, and from the pointer
const ROW = 36;  // px: an entry, about
/** One level at a time, in place, instead of submenus beside it: on a phone, which has no room beside a menu, and for
 *  a menu taller than the window. Every level can then scroll. */
const inLevels = (entries: MenuEntry[]) => hasSub(entries) && (isPhone() || entries.length * ROW > window.innerHeight - 24);

/** onLevel: how an entry with a submenu opens it in place (none: it opens beside the menu). */
function Entries({ entries, onLevel }: { entries: MenuEntry[]; onLevel?: (e: { label: string; sub: MenuEntry[] }) => void }) {
  const off = useClosed(), keysOf = useKeysOf();
  return <>{entries.map((e, i) => e === '-' ? <Menu.Divider key={i} />
    : 'h' in e ? <Menu.Label key={i}>{e.h}</Menu.Label>
    : 'sub' in e && onLevel ? <Menu.Item key={i} closeMenuOnClick={false} aria-haspopup="menu" rightSection="›" onClick={() => onLevel(e)}>{e.label}</Menu.Item>
    : 'sub' in e ? <Menu.Sub key={i} openDelay={OPEN_DELAY} closeDelay={CLOSE_DELAY} offset={4}>
        <Menu.Sub.Target><Menu.Sub.Item title={e.title || e.label}>{e.label}</Menu.Sub.Item></Menu.Sub.Target>
        <Menu.Sub.Dropdown data-context-menu miw={200} style={{ ...scroll(e.sub), ...off }}><Entries entries={e.sub} /></Menu.Sub.Dropdown>
      </Menu.Sub>
    : <Menu.Item key={i} title={e.title || e.label} disabled={e.disabled} rightSection={keysOf(e.id) && <span aria-hidden className={s.keys} data-keys={keysOf(e.id)} />} aria-keyshortcuts={keysOf(e.id)} data-danger={e.danger || undefined} closeMenuOnClick={!e.keep}
        color={e.on ? 'amber' : undefined} leftSection={e.on ? '●' : undefined}
        onClick={ev => e.run(ev)}
        onKeyDown={ev => {
          if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey || ev.shiftKey)) { ev.preventDefault(); closeMenu(); e.run(ev); }
        }}>
        {e.label}
      </Menu.Item>)}</>;
}

/** A menu closed and still fading out takes no clicks: the next one is for what is under it. */
const NO_CLICKS = { pointerEvents: 'none' as const };
const useClosed = () => useMenu(m => m.at ? undefined : NO_CLICKS);

const useMenu = create<{ at: { x: number; y: number } | null; entries: MenuEntry[] }>(() => ({ at: null, entries: [] }));

export function showMenu(x: number, y: number, entries: MenuEntry[]) {
  const at = { x, y };
  useMenu.setState({ at, entries });
  for (const e of entries) if (typeof e === 'object' && 'sub' in e && e.later) void e.later.catch(() => []).then(sub => {
    const now = useMenu.getState();
    if (now.at === at) useMenu.setState({ entries: now.entries.map(x => x === e ? { id: e.id, label: e.label, title: e.title, sub: sub.length ? sub : [{ h: 'None' }] } : x) });
  });
}
/** Under an element (a toolbar button). */
export function showMenuAt(el: Element, entries: MenuEntry[]) { const r = el.getBoundingClientRect(); showMenu(r.left, r.bottom + 4, entries); }
/** Under an element, what it lists still being read: open at once, and filled in when it is there, if it is still open. */
export function showMenuOnceRead(el: Element, later: Promise<MenuEntry[]>) {
  showMenuAt(el, [{ h: 'Reading…' }]);
  const at = useMenu.getState().at;
  void later.catch((): MenuEntry[] => [{ h: 'None' }]).then(entries => { if (useMenu.getState().at === at) showMenuAt(el, entries); });
}
export const closeMenu = () => useMenu.setState({ at: null });
export const menuOpen = () => useMenu.getState().at !== null;

export function ContextMenuHost() {
  const { at, entries } = useMenu();
  const [path, setPath] = useState<{ label: string; sub: MenuEntry[] }[]>([]);  // the levels opened in place, the last one shown
  useEffect(() => setPath([]), [at]);
  useEffect(() => setPath(p => p.map((l, i) => i ? l : (entries.find(e => typeof e === 'object' && 'sub' in e && e.label === l.label) as typeof l | undefined) ?? l)), [entries]);  // the level open has what was read since
  const levels = !!at && inLevels(entries), here = path[path.length - 1];
  // where it goes: at the pointer, on whichever side of it the window has room. Worked out as it is drawn,
  // before it is seen: placed afterwards, a menu opened near the bottom jumped under the pointer, and a click then
  // landed on another entry
  const [place, setPlace] = useState<{ x: number; y: number } | null>(null), box = useRef<HTMLDivElement | null>(null);
  const fit = useCallback(() => {
    const el = box.current, p = useMenu.getState().at;
    if (!el || !p) return;
    // past the edge: on the pointer's other side, as a system's own menus do, so the pointer is not on an entry; with
    // no room there either, as far back as it takes
    const along = (at: number, size: number, room: number) => at + size <= room ? at : at - size >= EDGE ? at - size : Math.max(EDGE, room - size);
    const x = along(p.x, el.offsetWidth, innerWidth - EDGE), y = along(p.y, el.offsetHeight + GAP, innerHeight - EDGE);
    setPlace(was => was?.x === x && was.y === y ? was : { x, y });
  }, []);
  const drawn = useCallback((el: HTMLDivElement | null) => { box.current = el; fit(); }, [fit]);
  useLayoutEffect(fit, [at, entries, path, fit]);
  const spot = place ?? at;
  // a press anywhere else closes it, seen before anything under it handles the press: a view that takes the pointer
  // for itself (the side panel's picture pans and zooms) cancels the mouse events the menu's own check listens to
  useEffect(() => {
    if (!at) return;
    const away = (e: PointerEvent) => { if (!(e.target as Element | null)?.closest?.('[role="menu"]')) closeMenu(); };
    document.addEventListener('pointerdown', away, true);
    return () => document.removeEventListener('pointerdown', away, true);
  }, [at]);
  return (
    <Menu opened={!!at} onChange={o => { if (!o) closeMenu(); }} position="bottom-start" offset={GAP} width={280} middlewares={{ flip: false, shift: false }} returnFocus={false}
      transitionProps={{ duration: 80 }}>
      <Menu.Target><div style={{ position: 'fixed', left: spot?.x ?? 0, top: spot?.y ?? 0, width: 1, height: 1, pointerEvents: 'none' }} /></Menu.Target>
      <Menu.Dropdown ref={drawn} data-context-menu key={path.length} style={{ ...(levels ? SCROLL : scroll(entries)), position: 'fixed', left: spot?.x, top: (spot?.y ?? 0) + GAP, ...(at ? {} : NO_CLICKS) }}>
        {here && <><Menu.Item closeMenuOnClick={false} leftSection="‹" aria-label={`Back from ${here.label}`} onClick={() => setPath(p => p.slice(0, -1))}>{here.label}</Menu.Item><Menu.Divider /></>}
        <Entries entries={here?.sub ?? entries} onLevel={levels ? e => setPath(p => [...p, e]) : undefined} />
      </Menu.Dropdown>
    </Menu>
  );
}
