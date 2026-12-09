// The Canvas tab: a ComfyUI workflow, edited here and run on the engine. Drag nodes (a group's frame moves
// what is inside it), wire an output to an input (or to a widget, which it then feeds), drop a link on empty
// canvas to add a node that takes it, double-click the canvas to add any node. Files (JSON, or a PNG with a
// workflow) and gallery images dropped on it open.
import { K } from '../../api/keys';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Background, ControlButton, Controls, MiniMap, ReactFlow, ReactFlowProvider, SelectionMode, applyNodeChanges, useReactFlow, useStore,
  type Connection, type Edge, type EdgeChange, type FinalConnectionState, type Node, type NodeChange, type OnConnectEnd,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { client, ok } from '../../api/client';
import { queryClient, useCanvasNodes } from '../../api/queries';
import { asking, Button, Icon, IconButton, NumberField, ProgressBar, QueueButton, TabStrip, TabView, Tip, showMenu, showMenuAt, toast, toastError, type MenuEntry } from '../../ui';
import { BYPASSED, SUB_IN, SUB_OUT, type CanvasWidget, connect, copyOf, disconnect, fits, inputSpecs, linkOf, move, MUTED, paste, specType, xy, type NodeDef, type Workflow } from './doc';
import { clearWorkflow, close, closeTabs, deleteSaved, download, duplicateTab, openFile, openImage, openNew, openSaved, pickFile, rename, run, save, saveAs, saveAsTemplate, stop } from './actions';
import { addGroupAt, alignNodes, canPaste, convertToSubgraph, copyNodes, deleteNodes, drawn, duplicate, groupMenu, groupNodes, leave, nodeMenu, pasteNodes, targets, toggleFlag, toggleMode } from './menus';
import { addMenu, addNode, VIRTUAL, type From, type To } from './adding';
import { ComfyNode, GroupNode, IONode, RerouteNode, typeColor, type NodeData } from './Nodes';
import { NodeSearch } from './NodeSearch';
import { LinkEdge } from './Link';
import { Toolbox } from './Toolbox';
import { PhoneGate } from './PhoneGate';
import { MissingBar } from './Missing';
import { Templates } from './Templates';
import { canvas, commit, commitGraph, edit, graph, prepared, redo, undo, switchTab, useCanvas, useGraph, useTabs } from './store';
import { addIO, definitions, graphAt, withGraph } from './subgraph';
import s from './Canvas.module.css';

const TITLE = 30;  // a workflow file's node position is below its title bar
const nodeTypes = { comfy: ComfyNode, reroute: RerouteNode, group: GroupNode, sgio: IONode };
const edgeTypes = { link: LinkEdge };
type Defs = Record<string, NodeDef>;

// ---------------------------------------------------------------- the workflow as React Flow's nodes and edges
function build(wf: Workflow, picked: number[], prev: Node[]): Node[] {
  const before = new Map(prev.map(n => [n.id, n]));
  const groups: Node[] = (wf.groups ?? []).map((g, i) => {
    const id = `g:${i}`, [x, y, w, h] = g.bounding, p = before.get(id);
    const data = { i, title: g.title, color: g.color, w, h };
    return p && p.position.x === x && p.position.y === y && JSON.stringify(p.data) === JSON.stringify(data) ? p
      : { ...p, id, type: 'group', position: { x, y }, width: w, height: h, data, zIndex: -1 };
  });
  const nodes = wf.nodes.map(n => {
    const id = String(n.id), p = before.get(id), sel = picked.includes(n.id), [x, y] = xy(n.pos);
    if (p && (p.data as NodeData).n === n && !!p.selected === sel) return p;
    return { ...p, id, type: n.type === 'Reroute' ? 'reroute' : 'comfy', position: { x, y: y - TITLE }, data: { n }, selected: sel, draggable: n.flags?.pinned ? false : undefined, className: n.flags?.pinned ? 'nopan' : undefined };
  });
  const io: Node[] = [];
  for (const [kind, box, id] of [['inputs', wf.inputNode, String(SUB_IN)], ['outputs', wf.outputNode, String(SUB_OUT)]] as const) {
    if (!box) continue;
    const p = before.get(id), slots = wf[kind] ?? [], [x, y] = box.bounding;
    io.push(p && (p.data as { slots: unknown }).slots === slots && p.position.x === x && p.position.y === y ? p
      : { ...p, id, type: 'sgio', position: { x, y }, data: { kind, slots }, deletable: false });
  }
  return [...groups, ...io, ...nodes];
}

function inputType(wf: Workflow, defs: Defs | undefined, node: string, handle: string): unknown {
  if (node === String(SUB_OUT)) return handle === 'in:new' ? '*' : wf.outputs?.[+handle.slice(3)]?.type;
  const n = wf.nodes.find(x => String(x.id) === node), name = handle.slice(3);
  const slot = n?.inputs?.find(x => x.name === name);
  if (slot) return slot.type;
  const spec = n && defs?.[n.type] && inputSpecs(defs[n.type]).find(([k]) => k === name)?.[1];
  return spec ? specType(spec) : '*';
}
function wire(w: Workflow, c: Connection, defs: Defs | undefined) {
  const to = w.nodes.find(n => String(n.id) === c.target);
  return connect(w, +c.source, +c.sourceHandle!.slice(4), +c.target, c.targetHandle!.slice(3), to && defs?.[to.type]);
}
const outputType = (wf: Workflow, node: string, handle: string) => node === String(SUB_IN)
  ? handle === 'out:new' ? '*' : wf.inputs?.[+handle.slice(4)]?.type
  : wf.nodes.find(x => String(x.id) === node)?.outputs?.[+handle.slice(4)]?.type;

/** A link made on a subgraph's canvas to its "new" input or output slot: the slot made (on every instance), then linked. */
function wireNew(c: Connection, defs: Defs | undefined, layouts: Record<string, CanvasWidget[]> | undefined) {
  const { wf, path } = canvas(), parent = graphAt(wf, path.slice(0, -1)), defId = parent?.nodes.find(n => n.id === path.at(-1))?.type;
  const g = prepared();
  if (!defId) return;
  if (c.sourceHandle === 'out:new') {
    const to = g.nodes.find(n => String(n.id) === c.target), name = c.targetHandle!.slice(3), type = String(inputType(g, defs, c.target, c.targetHandle!) ?? '*');
    const layout = to ? layouts?.[to.type] ?? [] : [], at = layout.findIndex(w => w.input === name);
    const value = at >= 0 && Array.isArray(to!.widgets_values) ? { value: to!.widgets_values[at] } : undefined;
    const [w1, k] = addIO(wf, defId, 'inputs', name, type, value);
    const g1 = graphAt(w1, path)!;
    commit(withGraph(w1, path, connect(g1, SUB_IN, k, +c.target, name, to && defs?.[to.type])));
  } else {
    const from = g.nodes.find(n => String(n.id) === c.source), slot = +c.sourceHandle!.slice(4), o = from?.outputs?.[slot];
    const [w1, k] = addIO(wf, defId, 'outputs', String(o?.name ?? o?.type ?? 'output'), String(o?.type ?? '*'));
    const g1 = graphAt(w1, path)!;
    commit(withGraph(w1, path, connect(g1, +c.source, slot, SUB_OUT, String(k), undefined)));
  }
}

function Flow() {
  const wf = useGraph(), picked = useCanvas(c => c.picked), opened = useCanvas(c => c.opened);
  const { data: info } = useCanvasNodes();
  const defs = info?.nodes as unknown as Defs | undefined;
  const rf = useReactFlow();
  const linking = useStore(x => x.connection.inProgress);  // a link being drawn: every socket shows
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edgeSel, setEdgeSel] = useState<string[]>([]);
  // while a field of a node has the cursor, Shift is the field's (Shift+click selects text up to there), not the canvas's
  const [typing, setTyping] = useState(false);
  const inField = (el: EventTarget | null) => el instanceof HTMLElement && (el.matches('input, textarea, select') || el.isContentEditable);
  const wrap = useRef<HTMLDivElement>(null);

  useEffect(() => { setNodes(prev => build(wf, picked, prev)); }, [wf, picked]);
  useEffect(() => { const t = setTimeout(() => rf.fitView({ padding: 0.1 }), 60); return () => clearTimeout(t); }, [opened, rf]);
  useEffect(() => {
    view = { zoom: by => void (by > 0 ? rf.zoomIn({ duration: 120 }) : rf.zoomOut({ duration: 120 })),
      fit: () => { const picked = canvas().picked.map(id => ({ id: String(id) })); void rf.fitView({ padding: 0.15, duration: 150, ...(picked.length ? { nodes: picked } : {}) }); } };
    return () => { view = null; };
  }, [rf]);

  const edges: Edge[] = useMemo(() => wf.links.map(linkOf).map(l => {
    const to = wf.nodes.find(n => n.id === l[3]), name = l[3] === SUB_OUT ? String(l[4]) : to?.inputs?.[l[4]]?.name ?? '';
    const off = to?.mode === MUTED || to?.mode === BYPASSED;
    return { id: String(l[0]), type: 'link', source: String(l[1]), sourceHandle: `out:${l[2]}`, target: String(l[3]), targetHandle: `in:${name}`,
      selected: edgeSel.includes(String(l[0])), style: { stroke: typeColor(l[5]), strokeWidth: 2, opacity: off ? 0.35 : 1 } };
  }), [wf, edgeSel]);

  // ---- moving, selecting, deleting
  const onNodesChange = useCallback((all: NodeChange[]) => {
    // a node's height follows its content: widening one sets only its width (in the workflow)
    const changes = all.filter(c => !(c.type === 'dimensions' && c.resizing !== undefined && !c.id.startsWith('g:')));
    setNodes(n => applyNodeChanges(changes, n));
    const sel = changes.filter(c => c.type === 'select');
    if (sel.length) {
      const now = new Set(canvas().picked);
      for (const c of sel) if (c.type === 'select' && !c.id.startsWith('g:')) { if (c.selected) now.add(+c.id); else now.delete(+c.id); }
      canvas().set({ picked: [...now] });
    }
    const gone = changes.flatMap(c => c.type === 'remove' && !c.id.startsWith('g:') ? [+c.id] : []);
    if (gone.length) deleteNodes(gone);
  }, []);

  const inGroup = useRef<{ group: number; start: [number, number]; nodes: [number, [number, number]][] } | null>(null);
  const cloning = useRef(false);  // Alt held as the drag began: copies go where the nodes are dropped, the nodes stay
  const onNodeDragStart = useCallback((e: { altKey?: boolean }, node: Node) => {
    cloning.current = !!e.altKey && !node.id.startsWith('g:');
    if (!node.id.startsWith('g:')) { inGroup.current = null; return; }
    const i = +node.id.slice(2), g = graph().groups![i], [gx, gy, gw, gh] = g.bounding;
    const inside = graph().nodes.filter(n => { const [x, y] = xy(n.pos); return x >= gx && y >= gy && x < gx + gw && y < gy + gh; });
    inGroup.current = { group: i, start: [gx, gy], nodes: inside.map(n => [n.id, xy(n.pos)]) };
  }, []);
  const onNodeDrag = useCallback((_: unknown, node: Node) => {
    const g = inGroup.current;
    if (!g || node.id !== `g:${g.group}`) return;
    const dx = node.position.x - g.start[0], dy = node.position.y - g.start[1], at = new Map(g.nodes);
    setNodes(ns => ns.map(n => at.has(+n.id) ? { ...n, position: { x: at.get(+n.id)![0] + dx, y: at.get(+n.id)![1] + dy - TITLE } } : n));
  }, []);
  const onNodeDragStop = useCallback((_: unknown, _node: Node, dragged: Node[]) => {
    if (cloning.current) {
      cloning.current = false;
      const ids = dragged.filter(d => !d.id.startsWith('g:')).map(d => +d.id), wf = prepared(), clip = copyOf(wf, ids);
      const [next, made] = paste(wf, clip, [Math.min(...dragged.map(d => d.position.x)), Math.min(...dragged.map(d => d.position.y + TITLE))]);
      const home = new Map(wf.nodes.map(n => [String(n.id), xy(n.pos)]));
      setNodes(ns => ns.map(n => home.has(n.id) && ids.includes(+n.id) ? { ...n, position: { x: home.get(n.id)![0], y: home.get(n.id)![1] - TITLE } } : n));
      commitGraph(next, '', { picked: made });
      return;
    }
    const g = inGroup.current;
    edit(w => {
      let out = w;
      for (const d of dragged) {
        if (d.id.startsWith('g:')) {
          const i = +d.id.slice(2), [, , gw, gh] = out.groups![i].bounding;
          out = { ...out, groups: out.groups!.map((x, k) => k === i ? { ...x, bounding: [d.position.x, d.position.y, gw, gh] as [number, number, number, number] } : x) };
          if (g && g.group === i) {
            const dx = d.position.x - g.start[0], dy = d.position.y - g.start[1];
            for (const [id, [x, y]] of g.nodes) if (!dragged.some(o => o.id === String(id))) out = move(out, id, [x + dx, y + dy]);
          }
        } else out = move(out, +d.id, [d.position.x, d.position.y + TITLE]);
      }
      return out;
    });
    inGroup.current = null;
  }, []);

  const onEdgesChange = useCallback((changes: EdgeChange[]) => {
    const sel = changes.filter(c => c.type === 'select');
    if (sel.length) setEdgeSel(cur => { const now = new Set(cur); for (const c of sel) if (c.type === 'select') { if (c.selected) now.add(c.id); else now.delete(c.id); } return [...now]; });
    const gone = changes.flatMap(c => c.type === 'remove' ? [+c.id] : []);
    if (gone.length) edit(w => gone.reduce(disconnect, w));
  }, []);

  // ---- wiring
  const valid = useCallback((c: Connection | Edge) => !!c.sourceHandle && !!c.targetHandle && c.source !== c.target
    && fits(outputType(graph(), c.source, c.sourceHandle), inputType(graph(), defs, c.target, c.targetHandle)), [defs]);
  const onConnect = useCallback((c: Connection) => {
    if (c.sourceHandle === 'out:new' || c.targetHandle === 'in:new') wireNew(c, defs, info?.widgets);
    else edit(w => wire(w, c, defs));
  }, [defs, info]);
  const reconnected = useRef(true);
  const onReconnect = useCallback((old: Edge, c: Connection) => { reconnected.current = true; edit(w => wire(disconnect(w, +old.id), c, defs)); }, [defs]);
  /** A link let go off a socket, as ComfyUI: on a node, it takes the node's first fitting input (or output);
   * on empty canvas, a menu (Search, a few nodes that take it, a reroute), or with Shift the search at once. */
  const onConnectEnd: OnConnectEnd = useCallback((e: MouseEvent | TouchEvent, st: FinalConnectionState) => {
    if (st.isValid || st.toHandle || !st.fromHandle || !st.fromNode || st.fromHandle.id === 'out:new' || st.fromHandle.id === 'in:new') return;
    const p = 'changedTouches' in e ? e.changedTouches[0] : e, at = rf.screenToFlowPosition({ x: p.clientX, y: p.clientY });
    const onto = (document.elementFromPoint(p.clientX, p.clientY) as Element | null)?.closest('.react-flow__node')?.getAttribute('data-id');
    const g = graph(), fromOut = st.fromHandle.type === 'source';
    if (onto && /^\d+$/.test(onto) && onto !== st.fromNode.id) {  // dropped on a node
      const node = g.nodes.find(n => String(n.id) === onto), d = node && defs?.[node.type];
      if (fromOut) {
        const type = outputType(g, st.fromNode.id, st.fromHandle.id ?? 'out:0');
        const names = [...(node?.inputs ?? []).map(x => x.name), ...(d ? inputSpecs(d).map(([n]) => n) : [])].filter((n, i, a) => a.indexOf(n) === i);
        const ok = names.filter(n => fits(type, inputType(g, defs, onto, `in:${n}`)));
        const free = ok.find(n => node?.inputs?.find(x => x.name === n)?.link == null) ?? ok[0];
        if (free != null) edit(w => wire(w, { source: st.fromNode!.id, sourceHandle: st.fromHandle!.id!, target: onto, targetHandle: `in:${free}` }, defs));
      } else {
        const want = inputType(g, defs, st.fromNode.id, st.fromHandle.id ?? '');
        const k = (node?.outputs ?? []).findIndex(o => fits(o.type, want));
        if (k >= 0) edit(w => wire(w, { source: onto, sourceHandle: `out:${k}`, target: st.fromNode!.id, targetHandle: st.fromHandle!.id! }, defs));
      }
      return;
    }
    // on empty canvas: from an output, nodes that take it; from an input, nodes that give it (ComfyUI's release menu)
    let from: From | undefined, to: To | undefined, type: string;
    if (fromOut) {
      const slot = +(st.fromHandle.id ?? 'out:0').slice(4);
      type = String(outputType(g, st.fromNode.id, `out:${slot}`) ?? '*');
      from = { node: +st.fromNode.id, slot, type };
    } else {
      const node = g.nodes.find(n => String(n.id) === st.fromNode!.id);
      type = String(inputType(g, defs, st.fromNode.id, st.fromHandle.id ?? '') ?? '*');
      to = { node: +st.fromNode.id, input: (st.fromHandle.id ?? '').slice(3), type, def: node && defs?.[node.type] };
    }
    const search = () => canvas().set({ search: { x: at.x, y: at.y, from, to } });
    if (e.shiftKey) { search(); return; }
    const widgets = (info?.widgets ?? {}) as Record<string, CanvasWidget[]>;
    const fitting = (d: NodeDef) => fromOut ? inputSpecs(d).some(([, sp]) => fits(specType(sp), type))
      : (Array.isArray(d.output) ? d.output : []).some(o => o !== '*' && fits(o, type));
    const near = Object.values(defs ?? {}).filter(fitting)
      .sort((a, b) => Number(!!a.category?.includes('/')) - Number(!!b.category?.includes('/')) || (a.display_name ?? a.name).localeCompare(b.display_name ?? b.name)).slice(0, 8);
    showMenu(p.clientX, p.clientY, [
      { label: 'Search...', title: 'Shift', run: search },
      ...(near.length ? ['-' as const, ...near.map(d => ({ label: d.display_name ?? d.name, run: () => addNode(d, { ...at, from, to }, widgets) }))] : []),
      '-',
      { label: 'Add reroute', run: () => addNode(VIRTUAL.find(v => v.name === 'Reroute')!, { x: fromOut ? at.x : at.x - 26, y: at.y, from, to }, widgets) },
    ]);
  }, [rf, defs, info]);

  /** A middle click on a socket: a reroute beside it, linked to it (ComfyUI's Comfy.Node.MiddleClickRerouteNode). */
  const onAuxClick = (e: React.MouseEvent) => {
    const h = e.button === 1 ? (e.target as Element).closest('.react-flow__handle') : null;
    const node = h?.getAttribute('data-nodeid'), id = h?.getAttribute('data-handleid');
    if (!h || !node || !/^\d+$/.test(node) || !id || id.endsWith(':new')) return;
    e.preventDefault();
    const g = graph(), n = g.nodes.find(x => String(x.id) === node), box = rf.getNode(node);
    if (!n || !box || n.flags?.collapsed) return;
    const y = rf.screenToFlowPosition({ x: e.clientX, y: e.clientY }).y - 8, width = box.measured?.width ?? 300;
    const reroute = VIRTUAL.find(v => v.name === 'Reroute')!, widgets = (info?.widgets ?? {}) as Record<string, CanvasWidget[]>;
    if (id.startsWith('out:')) {
      const slot = +id.slice(4);
      addNode(reroute, { x: box.position.x + width + 30, y, from: { node: n.id, slot, type: String(n.outputs?.[slot]?.type ?? '*') } }, widgets);
    } else {
      addNode(reroute, { x: box.position.x - 30 - 26, y, to: { node: n.id, input: id.slice(3), type: String(inputType(g, defs, node, id) ?? '*'), def: defs?.[n.type] } }, widgets);
    }
  };

  // ---- dropping files and gallery images
  const onDrop = (e: React.DragEvent) => {
    const f = e.dataTransfer.files[0], uri = e.dataTransfer.getData('text/uri-list');
    const img = /\/file\/(\d+)\//.exec(uri ?? '');
    if (f || img) e.preventDefault();
    if (f) void openFile(f); else if (img) void openImage(+img[1]);
  };

  const look = useCanvas(c => c.view), hand = look.hand;
  return <div ref={wrap} className={`${s.flow} ${linking ? s.linking : ''} ${look.links ? '' : s.noLinks}`} onDragOver={e => e.preventDefault()} onDrop={onDrop} onAuxClick={onAuxClick}
    onFocus={e => setTyping(inField(e.target))} onBlur={e => setTyping(inField(e.relatedTarget))}
    onMouseMove={e => { const p = rf.screenToFlowPosition({ x: e.clientX, y: e.clientY }); pointer = [p.x, p.y]; }}
    onDoubleClick={e => { if ((e.target as Element).classList.contains('react-flow__pane')) addNodeAt(rf.screenToFlowPosition({ x: e.clientX, y: e.clientY })); }}>
    <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes} edgesFocusable={false} colorMode="dark" minZoom={0.05} maxZoom={3} zoomOnDoubleClick={false}
      onNodesChange={onNodesChange} onEdgesChange={onEdgesChange} onNodeDragStart={onNodeDragStart} onNodeDrag={onNodeDrag} onNodeDragStop={onNodeDragStop}
      onNodeClick={(e, node) => {  // a click without Ctrl or Shift: that node alone, as in ComfyUI
        if (e.ctrlKey || e.metaKey || e.shiftKey || node.id.startsWith('g:') || node.type === 'sgio') return;
        if (canvas().picked.length > 1 || !canvas().picked.includes(+node.id)) canvas().set({ picked: [+node.id] });
      }}
      onNodeContextMenu={(e, node) => {  // a right click, as in ComfyUI: a node's menu, a group's
        e.preventDefault();
        if (node.id.startsWith('g:')) { showMenu(e.clientX, e.clientY, groupMenu(+node.id.slice(2))); return; }
        if (node.type === 'sgio') return;
        const id = +node.id;
        if (!canvas().picked.includes(id)) canvas().set({ picked: [id] });
        showMenu(e.clientX, e.clientY, nodeMenu(id));
      }}
      onSelectionContextMenu={(e, ns) => { e.preventDefault(); const first = ns.find(n => !n.id.startsWith('g:') && n.type !== 'sgio'); if (first) showMenu(e.clientX, e.clientY, nodeMenu(+first.id)); }}
      onPaneContextMenu={e => { e.preventDefault(); showMenu(e.clientX, e.clientY, canvasMenu(rf.screenToFlowPosition({ x: e.clientX, y: e.clientY }), info)); }}
      onConnect={onConnect} isValidConnection={valid} onConnectEnd={onConnectEnd}
      edgesReconnectable onReconnectStart={() => { reconnected.current = false; }} onReconnect={onReconnect}
      onReconnectEnd={(_, edge) => { if (!reconnected.current) edit(w => disconnect(w, +edge.id)); reconnected.current = true; }}
      deleteKeyCode={['Delete', 'Backspace']} multiSelectionKeyCode={typing ? ['Control', 'Meta'] : ['Control', 'Meta', 'Shift']}
      selectionKeyCode={typing || hand ? null : ['Control', 'Meta', 'Shift']} selectionMode={SelectionMode.Partial}
      nodesDraggable={!hand} nodesConnectable={!hand} elementsSelectable={!hand}>
      <Background gap={20} size={1} color="#2a303a" />
      <Toolbox />
      <Controls showInteractive={false}>  {/* and ComfyUI's canvas toolbar: select or hand, the minimap, the links */}
        <ControlButton onClick={() => setView({ hand: !hand })} title={hand ? 'Select (V)' : 'Hand (H)'} aria-label={hand ? 'Select' : 'Hand'}>
          <Icon name={hand ? 'pointer' : 'hand'} size={14} /></ControlButton>
        <ControlButton onClick={() => setView({ minimap: !look.minimap })} title={`${look.minimap ? 'Hide' : 'Show'} minimap (Alt+Shift+M)`} aria-label={`${look.minimap ? 'Hide' : 'Show'} minimap`}>
          <Icon name="map" size={14} /></ControlButton>
        <ControlButton onClick={() => setView({ links: !look.links })} title={look.links ? 'Hide links' : 'Show links'} aria-label={look.links ? 'Hide links' : 'Show links'}>
          <Icon name={look.links ? 'link' : 'linkOff'} size={14} /></ControlButton>
      </Controls>
      {look.minimap && <MiniMap position="bottom-right" style={{ marginBottom: 56 }} pannable zoomable nodeColor="#3a4250" maskColor="rgba(10,12,16,.7)" />}  {/* as ComfyUI's, clear of the Preview button */}
    </ReactFlow>
    <MissingBar />
    {!wf.nodes.length && <div className={s.empty}><span className="muted">Empty workflow</span>
      <Button onClick={() => addNodeAt(rf.screenToFlowPosition(center(wrap.current)))}>Add node</Button></div>}
  </div>;
}

/** A node's box as drawn: x, y, width, height. */
const boxOf = (rf: ReturnType<typeof useReactFlow>) => (id: number): [number, number, number, number] | null => {
  const n = rf.getNode(String(id));
  return n ? [n.position.x, n.position.y, n.measured?.width ?? 300, n.measured?.height ?? 100] : null;
};
let view: { zoom: (by: 1 | -1) => void; fit: () => void } | null = null;  // Alt+=, Alt+-, "." (set by the canvas, which has the view)
const reloadNodes = () => { void queryClient.fetchQuery({ queryKey: [K.canvasNodes], queryFn: () => ok(client.GET('/api/canvas/nodes', { params: { query: { fresh: true } } })) }).then(() => toast('Nodes reloaded'), toastError); };
let groupKey: (() => void) | null = null;
/** The canvas toolbar's switches (ComfyUI's): hand or select, the minimap, the links. */
const setView = (p: Partial<ReturnType<typeof canvas>['view']>) => canvas().set({ view: { ...canvas().view, ...p } });  // Ctrl+G, set by the toolbar (which knows the boxes)

let pointer: [number, number] | null = null;  // where pasting puts nodes: the last place the mouse was on the canvas
const viewCenter = () => { const el = document.querySelector<HTMLElement>(`.${s.flow}`), r = el?.getBoundingClientRect(); return r ? { x: r.left + r.width / 3, y: r.top + r.height / 3 } : { x: 300, y: 200 }; };

const center = (el: HTMLElement | null) => { const r = el?.getBoundingClientRect(); return r ? { x: r.left + r.width / 2, y: r.top + r.height / 3 } : { x: 300, y: 200 }; };
const addNodeAt = (p: { x: number; y: number }) => canvas().set({ search: { x: p.x, y: p.y } });

// ---------------------------------------------------------------- the toolbar
/** Saved workflows as a menu: a "/" in a name is a folder, opening as a submenu, at any depth. */
function savedMenu(paths: string[], under = ''): MenuEntry[] {
  const folders = new Map<string, string[]>(), files: string[] = [];
  for (const p of paths) {
    const rest = p.slice(under.length), cut = rest.indexOf('/');
    if (cut < 0) files.push(p); else { const f = rest.slice(0, cut); folders.set(f, [...folders.get(f) ?? [], p]); }
  }
  const byName = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
  return [
    ...[...folders.keys()].sort(byName).map(f => ({ label: f, sub: savedMenu(folders.get(f)!, `${under}${f}/`) })),
    ...files.sort(byName).map(p => ({ label: p.slice(under.length).replace(/\.json$/, ''), run: () => openSaved(p) })),
  ];
}

async function openMenu(el: Element) {
  const saved = await queryClient.fetchQuery({ queryKey: [K.canvasWorkflows], queryFn: () => ok(client.GET('/api/canvas/workflows')), staleTime: 0 }).catch(() => [] as string[]);
  showMenuAt(el, [
    { label: 'New', run: openNew },
    { label: 'From file...', title: 'JSON, or a PNG with a workflow', run: pickFile },
    { label: 'Templates...', run: () => canvas().set({ templates: true }) },
    ...(saved.length ? ['-' as const, { h: 'Saved' }, ...savedMenu(saved)] : []),
  ]);
}

/** A tab's menu, as ComfyUI's: what can be done to its workflow, then closing it and the tabs around it. */
function tabMenu(id: number, x: number, y: number) {
  const order = canvas().order, at = order.indexOf(id), saved = id === canvas().id ? !!canvas().name : !!canvas().others.find(t => t.id === id)?.name;
  const on = (fn: () => unknown) => () => { switchTab(id); void fn(); };
  showMenu(x, y, [
    { label: saved ? 'Rename...' : 'Save as...', run: on(saved ? rename : saveAs) },
    { label: 'Duplicate', run: on(duplicateTab) },
    '-',
    { label: 'Save', title: 'Ctrl+S', run: on(save) },
    { label: 'Save as...', run: on(saveAs) },
    { label: 'Export', run: on(download) },
    '-',
    { label: 'Clear workflow', run: on(clearWorkflow) },
    ...(saved ? [{ label: 'Delete...', danger: true, run: on(deleteSaved) }] : []),
    '-',
    { label: 'Close tab', run: () => void close(id) },
    { label: 'Close tabs to the left', disabled: at <= 0, run: () => void closeTabs(order.slice(0, at)) },
    { label: 'Close tabs to the right', disabled: at >= order.length - 1, run: () => void closeTabs(order.slice(at + 1)) },
    { label: 'Close other tabs', disabled: order.length < 2, run: () => void closeTabs(order.filter(x => x !== id)) },
  ]);
}

/** The canvas's own menu (a right click on empty canvas), as ComfyUI's: add a node there (by category), add a group
 * there, paste there; with several nodes selected, what can be done to them together. */
function canvasMenu(at: { x: number; y: number }, info: ReturnType<typeof useCanvasNodes>['data']): MenuEntry[] {
  const defs = [...Object.values(info?.nodes ?? {}) as unknown as NodeDef[], ...VIRTUAL], widgets = (info?.widgets ?? {}) as Record<string, CanvasWidget[]>;
  const picked = canvas().picked;
  return [
    { label: 'Add node', sub: addMenu(defs, at, widgets) },
    { label: 'Search nodes...', run: () => addNodeAt(at) },
    { label: 'Add group', run: () => addGroupAt(at.x, at.y) },
    { label: 'Paste', title: 'Ctrl+V', disabled: !canPaste(), run: () => pasteNodes([at.x, at.y]) },
    ...(picked.length > 1 ? ['-' as const, { label: `Convert ${picked.length} nodes to subgraph`, run: () => convertToSubgraph(picked) },
      { label: 'Align', sub: (['top', 'bottom', 'left', 'right'] as const).map(side => ({ label: side[0].toUpperCase() + side.slice(1), run: () => alignNodes(picked, side) })) }] : []),
  ];
}

/** The node a job id names ("10:3": node 3 inside instance 10), wherever it is. */
function nodeOf(wf: Workflow, id: string) {
  const parts = id.split(':').map(Number), g = graphAt(wf, parts.slice(0, -1));
  return g?.nodes.find(x => x.id === parts.at(-1)) ?? null;
}

/** Where the canvas is: the workflow, and the subgraphs entered (each a way back out). */
function Crumbs() {
  const wf = useCanvas(c => c.wf), path = useCanvas(c => c.path), name = useCanvas(c => c.name);
  const defs = definitions(wf);
  const label = name?.split('/').pop()?.replace(/\.json$/, '') ?? 'Untitled';
  if (!path.length) return null;
  return <span className={s.crumbs}>
    <Button tone="quiet" size="xs" onClick={() => leave(0)}>{label}</Button>
    {path.map((id, i) => {
      const n = graphAt(wf, path.slice(0, i))?.nodes.find(x => x.id === id), d = n && defs.get(n.type);
      return <span key={i}>› {i < path.length - 1 ? <Button tone="quiet" size="xs" onClick={() => leave(i + 1)}>{n?.title || d?.name}</Button> : <b>{n?.title || d?.name}</b>}</span>;
    })}
  </span>;
}

/** The run started from this tab: waiting in the queue, or the node at work and its steps; Cancel takes it off. */
function RunState() {
  const r = useCanvas(c => c.run), wf = useCanvas(c => c.wf);
  const { data } = useCanvasNodes();
  if (!r || r.state?.finished) return r?.state?.error ? <span className="bad">Failed: {r.state.error.message}</span> : null;
  const st = r.state, n = st?.node ? nodeOf(wf, st.node) : null;
  const which = r.of && r.of > 1 ? `Run ${r.at ?? 1} of ${r.of}: ` : '';
  const doing = n ? n.title || (data?.nodes[n.type] as { display_name?: string } | undefined)?.display_name || n.type : 'Waiting in the queue';
  return <span className={s.state}>{which}{doing}{st?.progress && ` ${st.progress.value}/${st.progress.max}`}
    {n && <ProgressBar w={100} value={st?.progress ? 100 * st.progress.value / st.progress.max : 0} />}
    <Button tone="quiet" size="xs" onClick={stop}>Cancel run</Button></span>;
}

function editMenu(el: Element, at: () => [number, number], box: (id: number) => [number, number, number, number] | null) {
  const n = canvas().picked.length, { past, future } = canvas();
  showMenuAt(el, [
    { label: 'Undo', title: 'Ctrl+Z', disabled: !past.length, run: undo },
    { label: 'Redo', title: 'Ctrl+Y', disabled: !future.length, run: redo },
    '-',
    { label: 'Copy', title: 'Ctrl+C', disabled: !n, run: () => copyNodes(targets()) },
    { label: 'Paste', title: 'Ctrl+V', disabled: !canPaste(), run: () => pasteNodes(at()) },
    { label: 'Paste with inputs', title: 'Ctrl+Shift+V', disabled: !canPaste(), run: () => pasteNodes(at(), true) },
    { label: 'Duplicate', title: 'Ctrl+D', disabled: !n, run: () => duplicate(targets()) },
    { label: 'Group', title: 'Ctrl+G', disabled: !n, run: () => groupNodes(targets(), box) },
    { label: 'Convert to subgraph', title: 'Ctrl+Shift+E', disabled: !n, run: () => convertToSubgraph(targets()) },
    '-',
    { label: 'Select all', title: 'Ctrl+A', run: () => canvas().set({ picked: graph().nodes.map(x => x.id) }) },
    { label: 'Fit view', title: '.', run: () => view?.fit() },
    { label: 'Reload nodes', title: 'R', run: reloadNodes },
    { label: 'Mute', title: 'Ctrl+M', disabled: !n, run: () => toggleMode(targets(), MUTED) },
    { label: 'Collapse', title: 'Alt+C', disabled: !n, run: () => toggleFlag(targets(), 'collapsed') },
    { label: 'Pin', title: 'P', disabled: !n, run: () => toggleFlag(targets(), 'pinned') },
    { label: 'Bypass', title: 'Ctrl+B', disabled: !n, run: () => toggleMode(targets(), BYPASSED) },
    { label: n > 1 ? `Delete ${n} nodes` : 'Delete', title: 'Delete', danger: true, disabled: !n, run: () => deleteNodes(targets()) },
  ]);
}

function Tools() {
  const name = useCanvas(c => c.name), dirty = useCanvas(c => c.dirty), inside = useCanvas(c => c.path.length > 0);
  const canUndo = useCanvas(c => c.past.length > 0), canRedo = useCanvas(c => c.future.length > 0);
  const rf = useReactFlow();
  const at = (): [number, number] => { const p = rf.screenToFlowPosition(viewCenter()); return [p.x, p.y]; };
  const box = boxOf(rf);
  useEffect(() => { groupKey = () => groupNodes(targets(), box); drawn.box = box; return () => { groupKey = null; drawn.box = null; }; });
  return <>
    <Button data-canvas-open onClick={e => openMenu(e.currentTarget)}>Open</Button>
    <Button onClick={save} disabled={!dirty && !!name}>Save</Button>
    <Button onClick={saveAs}>Save as...</Button>
    <Button onClick={e => showMenuAt(e.currentTarget, [{ label: 'Download', title: 'The workflow file', run: download },
      { label: 'Save as template...', run: saveAsTemplate }])}>Export</Button>
    <span className={s.sep} />
    <IconButton icon="undo" label="Undo" keys="Ctrl+Z" disabled={!canUndo} onClick={undo} />
    <IconButton icon="redo" label="Redo" keys="Ctrl+Y" disabled={!canRedo} onClick={redo} />
    <Button onClick={e => editMenu(e.currentTarget, at, box)}>Edit</Button>
    <Button onClick={() => { const [x, y] = at(); addNodeAt({ x, y }); }}>Add node</Button>
    {inside && <Crumbs />}
    <span className={s.spacer} />
    <RunState />
    <RunCount />
    <QueueButton label="Run" minWidth={90} onQueue={front => void run(front)} />
  </>;
}

// ---------------------------------------------------------------- keys (each also a control: the toolbar, a node's menu)
function useKeys() {
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (asking() || [...document.querySelectorAll('[role="dialog"]')].some(d => d.checkVisibility())) return;  // a window's keys are its own
      const mod = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
      const typing = (e.target as Element).closest?.('input, textarea, [contenteditable]');
      if (mod && k === 's') { e.preventDefault(); void (e.shiftKey ? saveAs() : save()); }
      else if (mod && !e.altKey && e.key === 'Enter' || e.shiftKey && e.key === 'Enter' && !typing) { e.preventDefault(); void run(e.shiftKey); }
      else if (mod && e.altKey && e.key === 'Enter') { e.preventDefault(); void stop(); }
      else if (mod && k === 'o') { e.preventDefault(); document.querySelector<HTMLElement>('[data-canvas-open]')?.click(); }
      else if (typing) return;
      else if (e.altKey && k === 'c') { e.preventDefault(); toggleFlag(targets(), 'collapsed'); }
      else if (e.altKey && (e.key === '=' || e.key === '+')) { e.preventDefault(); view?.zoom(1); }
      else if (e.altKey && e.key === '-') { e.preventDefault(); view?.zoom(-1); }
      else if (!mod && !e.altKey && k === 'p') { e.preventDefault(); toggleFlag(targets(), 'pinned'); }
      else if (!mod && !e.altKey && e.key === '.') { e.preventDefault(); view?.fit(); }
      else if (!mod && !e.altKey && k === 'r') { e.preventDefault(); reloadNodes(); }
      else if (!mod && !e.altKey && k === 'h') { e.preventDefault(); setView({ hand: true }); }
      else if (!mod && !e.altKey && k === 'v') { e.preventDefault(); setView({ hand: false }); }
      else if (e.altKey && e.shiftKey && k === 'm') { e.preventDefault(); setView({ minimap: !canvas().view.minimap }); }
      else if (mod && k === 'm') { e.preventDefault(); toggleMode(targets(), MUTED); }
      else if (mod && k === 'b') { e.preventDefault(); toggleMode(targets(), BYPASSED); }
      else if (mod && e.shiftKey && k === 'e') { e.preventDefault(); convertToSubgraph(targets()); }
      else if (mod && k === 'g') { e.preventDefault(); groupKey?.(); }
      else if (mod && k === 'd') { e.preventDefault(); duplicate(targets()); }
      else if (mod && k === 'a') { e.preventDefault(); canvas().set({ picked: graph().nodes.map(n => n.id) }); }
      else if (mod && (k === 'y' || k === 'z' && e.shiftKey)) { e.preventDefault(); redo(); }
      else if (mod && k === 'z') { e.preventDefault(); undo(); }
      else if (mod && k === 'c') { if (canvas().picked.length) { e.preventDefault(); copyNodes(targets()); } }
      else if (mod && k === 'v') { e.preventDefault(); pasteNodes(pointer ?? [0, 0], e.shiftKey); }
    };
    window.addEventListener('keydown', h);
    return () => window.removeEventListener('keydown', h);
  }, []);
}

function RunCount() {
  const count = useCanvas(c => c.count);
  return <Tip label="Runs per Run"><NumberField kind="count" size="sm" w={72} aria-label="Runs" prefix="×" value={count}
    onChange={v => canvas().set({ count: Math.max(1, Math.min(100, Number(v) || 1)) })} /></Tip>;
}

function TemplatesHost() {
  const open = useCanvas(c => c.templates);
  return <Templates opened={open} onClose={() => canvas().set({ templates: false })} />;
}

/** The open workflows, one tab each. */
function Strip() {
  const tabs = useTabs(), active = useCanvas(c => c.id);
  return <TabStrip active={active} onPick={switchTab} onClose={id => void close(id)} onNew={() => void openNew()} onMenu={tabMenu}
    tabs={tabs.map(t => ({ id: t.id, label: t.name?.replace(/\.json$/, '') ?? 'Untitled', dirty: t.dirty }))} />;
}

export function CanvasView() {
  useKeys();
  return <PhoneGate><ReactFlowProvider>
    <TabView flush tools={<Tools />} strip={<Strip />}><Flow /></TabView>
    <NodeSearch />
    <TemplatesHost />
  </ReactFlowProvider></PhoneGate>;
}
