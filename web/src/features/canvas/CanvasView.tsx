// The Canvas tab: a ComfyUI workflow, edited here and run on the engine. Drag nodes (a group's frame moves
// what is inside it), wire an output to an input (or to a widget, which it then feeds), drop a link on empty
// canvas to add a node that takes it, double-click the canvas to add any node. Files (JSON, or a PNG with a
// workflow) and gallery images dropped on it open.
import { ReactFlowProvider } from '@xyflow/react';
import { TabView } from '../../ui';
import { NodeSearch } from './NodeSearch';
import { PhoneGate } from './PhoneGate';
import { Strip, TemplatesHost, Tools, useKeys } from './CanvasBar';
import { Flow } from './Flow';
import { useNodesFirst } from './first';

export function CanvasView() {
  useKeys();
  useNodesFirst();
  return <PhoneGate><ReactFlowProvider>
    <TabView flush tools={<Tools />} strip={<Strip />}><Flow /></TabView>
    <NodeSearch />
    <TemplatesHost />
  </ReactFlowProvider></PhoneGate>;
}
