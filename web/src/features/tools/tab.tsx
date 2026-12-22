import type { TabDef } from '../../app/tabs';
import { TOOLS } from '../../app/tools';
import { ToolsView } from './ToolsView';

/** What a tool wants looked at, on the tab (each tool's alert, if it has one). */
const Alerts = () => <>{TOOLS.map(t => t.Alert && <t.Alert key={t.id} />)}</>;

export const tab: TabDef = { id: 'tools', label: 'Tools', icon: 'tools', order: 40, View: ToolsView, Badge: Alerts, place: 'tool' };
