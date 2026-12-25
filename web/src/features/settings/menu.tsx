import type { MenuDef } from '../../app/menu';
import { useSession } from '../../store/session';

export const menu: MenuDef[] = [{ id: 'settings', label: 'Settings', section: 10, order: 30, keys: ['Ctrl+,'], run: () => useSession.getState().set({ settings: true }) }];
