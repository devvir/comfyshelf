// The bar over the selected nodes, as ComfyUI's selection toolbox: delete; colour, align and group (several),
// convert to a subgraph; bypass, run the selected outputs, and the rest of the node's menu.
import { NodeToolbar, Position } from '@xyflow/react';
import { useCanvasNodes } from '../../api/queries';
import { IconButton, showMenuAt } from '../../ui';
import { alignNodes, colorMenu, convertToSubgraph, deleteNodes, drawn, groupNodes, nodeMenu, toggleMode } from './menus';
import { BYPASSED, type NodeDef } from './doc';
import { run } from './actions';
import { canvas, useCanvas, useDragging, useGraph } from './store';
import s from './Canvas.module.css';

export function Toolbox() {
  const picked = useCanvas(c => c.picked), path = useCanvas(c => c.path), g = useGraph();
  const { data } = useCanvasNodes();
  const dragging = useDragging(d => d.on);
  const ids = picked.filter(id => g.nodes.some(n => n.id === id));
  if (!ids.length || dragging) return null;  // not over nodes on the move
  const outs = ids.filter(id => { const n = g.nodes.find(x => x.id === id); return !!(n && (data?.nodes[n.type] as unknown as NodeDef | undefined)?.output_node); });
  const many = ids.length > 1;
  return <NodeToolbar nodeId={ids.map(String)} isVisible position={Position.Top} offset={10}>
    <div className={s.toolbox} role="toolbar" aria-label="Selected nodes">
      <IconButton icon="trash" size="md" label={many ? `Delete ${ids.length} nodes` : 'Delete'} onClick={() => deleteNodes(ids)} />
      <span className={s.toolSep} />
      <IconButton icon="palette" size="md" label="Color" onClick={e => showMenuAt(e.currentTarget, colorMenu(ids))} />
      {many && <IconButton icon="align" size="md" label="Align" onClick={e => showMenuAt(e.currentTarget,
        (['top', 'bottom', 'left', 'right'] as const).map(side => ({ label: side[0].toUpperCase() + side.slice(1), run: () => alignNodes(ids, side) })))} />}
      {many && <IconButton icon="frame" size="md" label="Group" command="canvas.group" onClick={() => drawn.box && groupNodes(ids, drawn.box)} />}
      <IconButton icon="subgraph" size="md" label="Convert to subgraph" command="canvas.subgraph" onClick={() => convertToSubgraph(ids)} />
      <span className={s.toolSep} />
      <IconButton icon="bypass" size="md" label="Bypass" command="canvas.bypass" onClick={() => toggleMode(ids, BYPASSED)} />
      {outs.length > 0 && <IconButton icon="play" size="md" label="Run the selected outputs" onClick={() => void run(false, outs.map(id => [...path, id].join(':')))} />}
      <IconButton icon="more" size="md" label="More" onClick={e => showMenuAt(e.currentTarget, nodeMenu(canvas().picked[0] ?? ids[0]))} />
    </div>
  </NodeToolbar>;
}
