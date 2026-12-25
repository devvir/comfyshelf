import { useWorkflows } from '../../api/queries';
import type { ToolDef } from '../../app/tools';
import { Tip } from '../../ui';
import { WorkflowsView } from './WorkflowsView';

function Attention() {
  return useWorkflows().data?.families.some(f => f.attention) ? <Tip label="Needs attention"><span className="warn">⚠</span></Tip> : null;
}

export const tools: ToolDef[] = [{ id: 'workflows', label: 'Workflows', page: 'library', group: 'Your library', order: 20, View: WorkflowsView, Alert: Attention, search: 'workflows' }];
