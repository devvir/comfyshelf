import type { MenuDef } from '../../app/menu';
import { goTab } from '../../app/nav';

export const menu: MenuDef[] = [{ id: 'docs', label: 'Documentation', section: 30, order: 10, run: () => goTab('help') }];
