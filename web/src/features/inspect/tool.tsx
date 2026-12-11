import type { ToolDef } from '../../app/tools';
import { InspectTool } from './InspectTool';

export const tools: ToolDef[] = [{ id: 'inspect', label: 'Inspect', group: 'Image tools', order: 70, View: InspectTool, search: 'checkers' }];
