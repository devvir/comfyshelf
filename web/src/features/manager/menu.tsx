import type { MenuDef } from '../../app/menu';
import { engineDo } from './actions';

export const menu: MenuDef[] = [{ id: 'restart', label: 'Restart engine', section: 20, order: 20, who: 'root', run: () => void engineDo('restart') }];
