// The engine in the menu: restart it, and update ComfyUI and its node packs (Tools > ComfyUI).
import type { MenuDef } from '../../app/menu';
import { goTool } from '../../app/nav';
import { engineDo } from './actions';

export const menu: MenuDef[] = [
  { id: 'restart', label: 'Restart engine', section: 20, order: 20, who: 'root', run: () => void engineDo('restart') },
  { id: 'update', label: 'Update', section: 20, order: 30, who: 'root', run: () => goTool('comfyui') },
];
