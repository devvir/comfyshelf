import type { TabDef } from '../../app/tabs';
import { ModelsView } from './ModelsView';

export const tab: TabDef = { id: 'models', label: 'Models', order: 40, View: ModelsView };
