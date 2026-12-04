import type { TabDef } from '../../app/tabs';
import { ManagerView } from './ManagerView';

export const tab: TabDef = { id: 'manager', label: 'Manager', order: 70, View: ManagerView };
