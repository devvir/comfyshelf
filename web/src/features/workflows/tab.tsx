import { useWorkflows } from '../../api/queries';
import type { TabDef } from '../../app/tabs';
import { Tip } from '../../ui';
import { WorkflowsView } from './WorkflowsView';

function Attention() {
  return useWorkflows().data?.families.some(f => f.attention) ? <Tip label="Needs attention"><span className="warn">⚠</span></Tip> : null;
}

export const tab: TabDef = { id: 'workflows', label: 'Workflows', order: 50, View: WorkflowsView, Badge: Attention };
