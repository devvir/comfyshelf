// The one context menu: opened at the cursor (or under a button) with a list of entries; an entry with
// `sub` opens a submenu beside it (hover, click or →), like a file manager's. Ctrl/Shift+click on an entry,
// or Ctrl/Shift+Enter on it, reaches its action with the modifiers.
import { Menu } from '@mantine/core';
import { create } from 'zustand';

export type MenuEvent = { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean };
export type MenuEntry =
  | { label: string; run: (e: MenuEvent) => void; danger?: boolean; on?: boolean; title?: string; disabled?: boolean; keep?: boolean }
  | { label: string; sub: MenuEntry[]; title?: string }
  | { h: string }
  | '-';

function Entries({ entries }: { entries: MenuEntry[] }) {
  return <>{entries.map((e, i) => e === '-' ? <Menu.Divider key={i} />
    : 'h' in e ? <Menu.Label key={i}>{e.h}</Menu.Label>
    : 'sub' in e ? <Menu.Sub key={i} openDelay={80} closeDelay={150}>
        <Menu.Sub.Target><Menu.Sub.Item title={e.title || e.label}>{e.label}</Menu.Sub.Item></Menu.Sub.Target>
        <Menu.Sub.Dropdown mah="70vh" style={{ overflowY: 'auto' }}><Entries entries={e.sub} /></Menu.Sub.Dropdown>
      </Menu.Sub>
    : <Menu.Item key={i} title={e.title || e.label} disabled={e.disabled} data-danger={e.danger || undefined} closeMenuOnClick={!e.keep}
        color={e.on ? 'amber' : undefined} leftSection={e.on ? '●' : undefined}
        onClick={ev => e.run(ev)}
        onKeyDown={ev => {
          if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey || ev.shiftKey)) { ev.preventDefault(); closeMenu(); e.run(ev); }
        }}>
        {e.label}
      </Menu.Item>)}</>;
}

const useMenu = create<{ at: { x: number; y: number } | null; entries: MenuEntry[] }>(() => ({ at: null, entries: [] }));

export function showMenu(x: number, y: number, entries: MenuEntry[]) { useMenu.setState({ at: { x, y }, entries }); }
/** Under an element (a toolbar button). */
export function showMenuAt(el: Element, entries: MenuEntry[]) { const r = el.getBoundingClientRect(); showMenu(r.left, r.bottom + 4, entries); }
export const closeMenu = () => useMenu.setState({ at: null });
export const menuOpen = () => useMenu.getState().at !== null;

export function ContextMenuHost() {
  const { at, entries } = useMenu();
  return (
    <Menu opened={!!at} onChange={o => { if (!o) closeMenu(); }} position="bottom-start" offset={2} width={280} returnFocus={false}
      transitionProps={{ duration: 80 }}>
      <Menu.Target><div style={{ position: 'fixed', left: at?.x ?? 0, top: at?.y ?? 0, width: 1, height: 1, pointerEvents: 'none' }} /></Menu.Target>
      <Menu.Dropdown mah="70vh" style={{ overflowY: 'auto' }}>
        <Entries entries={entries} />
      </Menu.Dropdown>
    </Menu>
  );
}
