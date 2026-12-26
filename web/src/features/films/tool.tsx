import type { ToolDef } from '../../app/tools';
import { FilmsView } from './FilmsView';

export const tools: ToolDef[] = [{ id: 'films', label: 'Films', page: 'library', group: 'Your library', order: 45, View: FilmsView }];
