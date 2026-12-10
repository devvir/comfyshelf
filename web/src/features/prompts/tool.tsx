import type { ToolDef } from '../../app/tools';
import { PromptsView } from './PromptsView';

export const tools: ToolDef[] = [{ id: 'prompts', label: 'Prompts', group: 'Your library', order: 30, View: PromptsView, search: 'prompts' }];
