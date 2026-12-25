import type { ToolDef } from '../../app/tools';
import { PrefsPage } from '../settings/Settings';

// Tools > Convert to video: the families in the picture menu's Convert to video (a setting each user has their own of)
export const tools: ToolDef[] = [
  { id: 'convert', label: 'Convert to video', page: 'tools', group: 'Image tools', order: 65, View: () => <PrefsPage group="Convert to video" />, search: 'settings' },
];
