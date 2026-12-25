import type { MenuDef } from '../../app/menu';
import { goTab } from '../../app/nav';

export const menu: MenuDef[] = [{ id: 'tools', label: 'Tools', section: 10, order: 10, run: () => goTab('tools') }];
