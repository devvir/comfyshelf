import type { ToolDef } from '../../app/tools';
import { ModelsView } from './ModelsView';

export const tools: ToolDef[] = [{ id: 'models', label: 'Models', page: 'library', group: 'Your library', order: 10, View: ModelsView, search: 'models' }];
