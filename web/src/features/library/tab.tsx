// The Library page: what you have (models, workflows, prompts, node packs, downloads, import). Its tools are found
// with the others (app/tools.ts), on the page they name.
import type { TabDef } from '../../app/tabs';
import { Alerts } from '../tools/tab';
import { ToolsView } from '../tools/ToolsView';

export const tab: TabDef = { id: 'library', label: 'Library', icon: 'library', order: 70, View: () => <ToolsView page="library" />,
  Badge: () => <Alerts page="library" />, place: 'tool', opens: 'menu' };
