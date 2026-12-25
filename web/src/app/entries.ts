// What the menus do, by keys: the entry with a command's id, run as a click on it would.
import { showMenu, toast, type MenuEntry } from '../ui';

const PLAIN = { shiftKey: false, ctrlKey: false, metaKey: false };  // the keys held are the shortcut's, not a Shift+click
const has = (es: MenuEntry[], id: string): boolean => es.some(e => typeof e === 'object' && !('h' in e) && (e.id === id || 'sub' in e && has(e.sub, id)));

/** Runs the entry with this id, as a click on it would; one with a submenu opens it at `at`. Says so when what is
 * selected has no such entry. */
export async function runEntry(entries: MenuEntry[], id: string, at: () => { x: number; y: number }): Promise<void> {
  const look = async (es: MenuEntry[]): Promise<boolean> => {
    for (const e of es) {
      if (typeof e !== 'object' || 'h' in e) continue;
      if ('sub' in e) {
        if (e.id !== id && !e.later && !has(e.sub, id)) continue;
        const sub = e.later ? await e.later.catch(() => []) : e.sub;
        if (e.id === id && sub.length) { const p = at(); showMenu(p.x, p.y, sub); return true; }
        if (await look(sub)) return true;
      } else if (e.id === id && !e.disabled) { e.run(PLAIN); return true; }
    }
    return false;
  };
  if (!await look(entries)) toast('This is not available for what is selected.');
}
