import type { MenuDef } from '../../app/menu';
import { useSession } from '../../store/session';

export const menu: MenuDef[] = [{ id: 'shortcuts', label: 'Shortcuts', section: 10, order: 40, keys: ['?'], run: () => useSession.getState().set({ shortcuts: true }) }];
