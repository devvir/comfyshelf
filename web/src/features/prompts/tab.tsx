import type { TabDef } from '../../app/tabs';
import { PromptsView } from './PromptsView';

export const tab: TabDef = { id: 'prompts', label: 'Prompts', order: 60, View: PromptsView };
