// The canvas shows a workflow as soon as the nodes it uses are known. The list of every node the engine has is
// megabytes and takes its time (longer on a phone): it is for adding nodes, and arrives behind. Until it does, the
// definitions of the workflow's own node types (a few kilobytes) stand in for it.
import { useEffect } from 'react';
import { client, ok } from '../../api/client';
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { useCanvas } from './store';
import { definitions } from './subgraph';
import type { Workflow } from './doc';

/** Every node type a workflow uses, its subgraphs' too. */
export function typesOf(wf: Workflow): string[] {
  const out = new Set<string>();
  for (const g of [wf, ...definitions(wf).values()]) for (const n of g.nodes ?? []) out.add(n.type);
  return [...out].sort();
}

/** While the whole list is not in, the open workflow's node types are asked for alone and used at once. */
export function useNodesFirst(): void {
  const wf = useCanvas(c => c.wf);
  const types = typesOf(wf).join('\n');
  useEffect(() => {
    if (!types || queryClient.getQueryData([K.canvasNodes])) return;
    let over = false;
    void ok(client.POST('/api/canvas/nodes/of', { body: { types: types.split('\n') } })).then(part => {
      if (!over && !queryClient.getQueryData([K.canvasNodes])) queryClient.setQueryData([K.canvasNodes], part, { updatedAt: 1 });  // old from the start: the whole list is still asked for, and replaces it
    }).catch(() => {});  // the whole list is on its way all the same
    return () => { over = true; };
  }, [types]);
}
