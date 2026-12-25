import type { MenuDef } from '../../app/menu';
import { goTab } from '../../app/nav';

export const menu: MenuDef[] = [{ id: 'library', label: 'Library', section: 10, order: 20, run: () => goTab('library') }];
