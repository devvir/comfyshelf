import type { TabDef } from '../../app/tabs';
import { tools } from '../../app/tools';
import { ToolsView } from './ToolsView';

/** What a tool of the page wants looked at (each tool's alert, if it has one). */
export const Alerts = ({ page }: { page?: 'tools' | 'library' }) => <>{tools.use().filter(t => !page || t.page === page).map(t => t.Alert && <t.Alert key={t.id} />)}</>;

export const tab: TabDef = { id: 'tools', label: 'Tools', icon: 'tools', order: 60, View: () => <ToolsView page="tools" />,
  Badge: () => <Alerts page="tools" />, place: 'tool', opens: 'menu' };
