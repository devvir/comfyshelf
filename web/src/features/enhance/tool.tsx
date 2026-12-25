import type { ToolDef } from '../../app/tools';
import { PrefsPage } from '../settings/Settings';

const group = 'Image tools', page = 'tools';
export const tools: ToolDef[] = [
  { id: 'enhance', label: 'Enhance', page, group, order: 50, View: () => <PrefsPage group="Enhance" />, search: 'settings' },
  { id: 'auto', label: 'Auto enhance', page, group, order: 60, View: () => <PrefsPage group="Auto enhance" />, search: 'settings' },
];
