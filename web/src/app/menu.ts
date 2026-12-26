// The menu behind the avatar at the top right: each feature with entries there has a menu.tsx exporting `menu`
// (MenuDefs), found here by file name. A new entry is one new file (or one more entry in its feature's menu.tsx).
import { point } from '../lib/points';
import type { Access } from './who';

export interface MenuDef {
  id: string;
  label: string;
  /** Its part of the menu, top to bottom: 10 the pages (Tools, Library, Settings), 20 what the machine does (scan,
   *  restart, update), 30 the documentation, 40 the account. Parts are kept apart by a line. */
  section: number;
  /** Within its part, smallest first. */
  order: number;
  run: () => void;
  /** Who sees it: root only, or only someone signed in with a password (none: everyone). */
  who?: 'root' | 'signed-in';
  title?: string;
  /** Its keys as it comes (it is a command, menu.<id>: features/shell/commands.ts). */
  keys?: string[];
}

const found = import.meta.glob<{ menu: MenuDef[] }>('../features/*/menu.tsx', { eager: true });

export const menuEntries = point<MenuDef>('menu', Object.values(found).flatMap(m => m.menu), (a, b) => a.section - b.section || a.order - b.order);

/** The entries this user sees. */
export const menuFor = (a: Access | undefined, root: boolean) =>
  menuEntries.all().filter(m => !m.who || (m.who === 'root' ? root : !!a?.protected && !!a.signed_in && !!a.user));
