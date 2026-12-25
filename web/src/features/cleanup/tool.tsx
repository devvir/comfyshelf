import type { ToolDef } from '../../app/tools';
import { CleanupView } from './CleanupView';

export const tools: ToolDef[] = [{ id: 'cleanup', label: 'Clean up', page: 'library', group: 'Your library', order: 90, View: CleanupView }];
