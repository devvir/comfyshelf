import type { MenuDef } from '../../app/menu';
import { useSession } from '../../store/session';

export const menu: MenuDef[] = [{ id: 'update', label: 'Update', section: 20, order: 30, who: 'root', run: () => useSession.getState().set({ updates: true }) }];
