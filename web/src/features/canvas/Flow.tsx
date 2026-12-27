// The canvas itself: the workflow as nodes and links, and everything done to them with the mouse.
import { memo, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Background, ControlButton, Controls, MiniMap, ReactFlow, SelectionMode, ViewportPortal, applyNodeChanges, getViewportForBounds, useNodesInitialized, useReactFlow, useStore, useStoreApi,
  type Connection, type Edge, type EdgeChange, type FinalConnectionState, type Node, type NodeChange, type OnConnectEnd } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { useCanvasNodes } from '../../api/queries';
import { Button, Icon, showMenu, usePhone } from '../../ui';
import { BYPASSED, SUB_IN, SUB_OUT, type CanvasWidget, connect, copyOf, disconnect, fits, inputSpecs, linkOf, move, MUTED, paste, specType, wh, xy, type NodeDef, type Workflow } from './doc';
import { BATCH, LARGE, bounds, nearest } from './opening';
import { JOB_DRAG, openFile, openImage, openJob } from './actions';
import { deleteNodes, groupMenu, nodeMenu } from './menus';
import { addNode, VIRTUAL, type From, type To } from './adding';
import { ComfyNode, GroupNode, IONode, RerouteNode, typeColor, type NodeData } from './Nodes';
import { LinkEdge } from './Link';
import { Toolbox } from './Toolbox';
import { MissingBar } from './Missing';
import { canvas, commit, commitGraph, edit, graph, prepared, useCanvas, useDragging, useGraph, viewKey } from './store';
import { addIO, graphAt, withGraph } from './subgraph';
import s from './Canvas.module.css';
import { addNodeAt, center, live, setView } from './live';
import { canvasMenu } from './CanvasBar';

const TITLE = 30;  // a workflow file's node position is below its title bar
const nodeTypes = { comfy: ComfyNode, reroute: RerouteNode, group: GroupNode, sgio: IONode };
const edgeTypes = { link: LinkEdge };
type Defs = Record<string, NodeDef>;

// ---------------------------------------------------------------- the workflow as React Flow's nodes and edges
/** toCome: the nodes of a large workflow not drawn yet (opening.ts): left out here, and shown as plain boxes (ToCome). */
function build(wf: Workflow, picked: number[], prev: Node[], toCome?: ReadonlySet<number>): Node[] {
  const before = new Map(prev.map(n => [n.id, n]));
  const groups: Node[] = (wf.groups ?? []).map((g, i) => {
    const id = `g:${i}`, [x, y, w, h] = g.bounding, p = before.get(id);
    const data = { i, title: g.title, color: g.color, w, h };
    return p && p.position.x === x && p.position.y === y && JSON.stringify(p.data) === JSON.stringify(data) ? p
      : { ...p, id, type: 'group', position: { x, y }, width: w, height: h, data, zIndex: -1 };
  });
  const nodes = (toCome?.size ? wf.nodes.filter(n => !toCome.has(n.id)) : wf.nodes).map(n => {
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

export function Flow() {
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

  // a newly opened workflow is built anew (no size kept from the nodes of the workflow shown before), and hidden
  // until React Flow has measured every one of its nodes and the view fits them: the nodes never show where they
  // were and then jump
  const opening = useRef(-1);
  const [fitting, setFitting] = useState(false);
  // a large workflow (opening.ts): shown at once where the file places it, its nodes drawn in batches
  const [toCome, setToCome] = useState<ReadonlySet<number> | null>(null);
  const queue = useRef<number[]>([]);
  useEffect(() => {
    if (opening.current === opened) { setNodes(prev => build(wf, picked, prev, toCome ?? undefined)); return; }
    opening.current = opened;
    const all = wf.nodes.length > LARGE ? bounds(wf) : null, box = wrap.current?.getBoundingClientRect();
    if (all && box?.width) {
      const view = canvas().views?.[viewKey(canvas().path)] ?? getViewportForBounds(all, box.width, box.height, 0.05, 3, 0.1);
      void rf.setViewport(view);
      queue.current = nearest(wf, [(box.width / 2 - view.x) / view.zoom, (box.height / 2 - view.y) / view.zoom]);
      const later = new Set(queue.current.slice(BATCH));
      setToCome(later);
      setNodes(build(wf, picked, [], later));
      setFitting(false);
      return;
    }
    queue.current = [];
    setToCome(null);
    setFilling(false);
    const fresh = build(wf, picked, []);
    setNodes(fresh);
    setFitting(fresh.length > 0);
  }, [wf, picked, opened, toCome, rf]);
  useEffect(() => {  // the next batch, once the last one is painted
    if (!toCome?.size) return;
    let timer = 0;
    const frame = requestAnimationFrame(() => { timer = window.setTimeout(() => setToCome(now => {
      if (!now?.size) return now;
      const left = new Set(now);
      for (const id of [...left].sort((a, b) => queueAt(a) - queueAt(b)).slice(0, BATCH)) left.delete(id);
      return left;
    }), 0); });
    const order = new Map(queue.current.map((id, i) => [id, i])), queueAt = (id: number) => order.get(id) ?? 0;
    return () => { cancelAnimationFrame(frame); clearTimeout(timer); };
  }, [toCome]);
  const flowStore = useStoreApi(), measured = useNodesInitialized();
  useEffect(() => {
    if (!fitting || !flowStore.getState().nodesInitialized) return;  // the store's own: the nodes it holds now, all measured
    let live = true;
    const was = canvas().views?.[viewKey(canvas().path)];  // shown before: back where the view was
    void (was ? rf.setViewport(was) : rf.fitView({ padding: 0.1 })).then(() => { if (live) setFitting(false); });
    return () => { live = false; };
  }, [fitting, measured, rf, flowStore]);
  useEffect(() => {
    live.view = { zoom: by => void (by > 0 ? rf.zoomIn({ duration: 120 }) : rf.zoomOut({ duration: 120 })),
      fit: () => { const picked = canvas().picked.map(id => ({ id: String(id) })); void rf.fitView({ padding: 0.15, duration: 150, ...(picked.length ? { nodes: picked } : {}) }); } };
    return () => { live.view = null; };
  }, [rf]);

  // a node's box stays until the node itself is seen (React Flow shows a node once it has measured it): never a
  // moment with neither. filling: until the last one is
  const shown = useMemo(() => new Set(nodes.filter(n => n.measured?.width).map(n => n.id)), [nodes]);
  const [filling, setFilling] = useState(false);
  useEffect(() => { if (toCome?.size) setFilling(true); else if (filling && wf.nodes.every(n => shown.has(String(n.id)))) setFilling(false); }, [toCome, filling, wf, shown]);
  const edges: Edge[] = useMemo(() => wf.links.map(linkOf).filter(l => !toCome?.has(l[1]) && !toCome?.has(l[3])).map(l => {
    const to = wf.nodes.find(n => n.id === l[3]), name = l[3] === SUB_OUT ? String(l[4]) : to?.inputs?.[l[4]]?.name ?? '';
    const off = to?.mode === MUTED || to?.mode === BYPASSED;
    return { id: String(l[0]), type: 'link', source: String(l[1]), sourceHandle: `out:${l[2]}`, target: String(l[3]), targetHandle: `in:${name}`,
      selected: edgeSel.includes(String(l[0])), style: { stroke: typeColor(l[5]), strokeWidth: 2, opacity: off ? 0.35 : 1 } };
  }), [wf, edgeSel, toCome]);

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
    useDragging.setState({ on: true });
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
    useDragging.setState({ on: false });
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
    const f = e.dataTransfer.files[0], uri = e.dataTransfer.getData('text/uri-list'), job = e.dataTransfer.getData(JOB_DRAG);
    const img = /\/file\/(\d+)\//.exec(uri ?? '');
    if (f || img || job) e.preventDefault();
    if (f) void openFile(f); else if (job) void openJob(job); else if (img) void openImage(+img[1]);
  };

  const look = useCanvas(c => c.view), hand = look.hand;
  // On a phone a workflow fitted to the screen has fields too small to read. A field taken to type in is brought to a
  // size one can read: its node as wide as the screen, the field in the upper part (the keyboard takes the lower).
  // A canvas already that close is left as it is.
  const readable = (field: HTMLElement) => {
    const node = field.closest<HTMLElement>('.react-flow__node'), area = wrap.current;
    if (!node || !area) return;
    const n = node.getBoundingClientRect(), r = field.getBoundingClientRect(), now = rf.getZoom();
    const zoom = Math.min(1.4, Math.max(1, (area.clientWidth - 16) / (n.width / now)));
    if (now >= zoom * 0.85) return;
    const at = rf.screenToFlowPosition({ x: n.left + n.width / 2, y: r.top + r.height / 2 });
    void rf.setCenter(at.x, at.y + area.clientHeight * 0.25 / zoom, { zoom, duration: 150 });
  };
  const phone = usePhone();  // no minimap there: it covered a third of the canvas, nodes and their fields under it
  return <div ref={wrap} className={`${s.flow} ${linking ? s.linking : ''} ${look.links ? '' : s.noLinks} ${fitting ? s.fitting : ''}`} onDragOver={e => e.preventDefault()} onDrop={onDrop} onAuxClick={onAuxClick}
    onFocus={e => { setTyping(inField(e.target)); if (phone && inField(e.target)) readable(e.target as HTMLElement); }} onBlur={e => setTyping(inField(e.relatedTarget))}
    onMouseMove={e => { const p = rf.screenToFlowPosition({ x: e.clientX, y: e.clientY }); live.pointer = [p.x, p.y]; }}
    onDoubleClick={e => { if ((e.target as Element).classList.contains('react-flow__pane')) addNodeAt(rf.screenToFlowPosition({ x: e.clientX, y: e.clientY })); }}>
    <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes} edgesFocusable={false} colorMode="dark" minZoom={0.05} maxZoom={3} zoomOnDoubleClick={false}
      onMoveEnd={(_, v) => { if (!fitting) { const c = canvas(); c.set({ views: { ...(c.views ?? {}), [viewKey(c.path)]: v } }); } }}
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
      deleteKeyCode={null /* a command: canvas.delete */} multiSelectionKeyCode={typing ? ['Control', 'Meta'] : ['Control', 'Meta', 'Shift']}
      selectionKeyCode={typing || hand ? null : ['Control', 'Meta', 'Shift']} selectionMode={SelectionMode.Partial}
      nodesDraggable={!hand} nodesConnectable={!hand} elementsSelectable={!hand}>
      <Background gap={20} size={1} color="#2a303a" />
      {filling && <ViewportPortal><ToCome wf={wf} shown={shown} /></ViewportPortal>}
      <Toolbox />
      <Controls showInteractive={false}>  {/* and ComfyUI's canvas toolbar: select or hand, the minimap, the links */}
        <ControlButton onClick={() => setView({ hand: !hand })} title={hand ? 'Select (V)' : 'Hand (H)'} aria-label={hand ? 'Select' : 'Hand'}>
          <Icon name={hand ? 'pointer' : 'hand'} size={14} /></ControlButton>
        {!phone && <ControlButton onClick={() => setView({ minimap: !look.minimap })} title={`${look.minimap ? 'Hide' : 'Show'} minimap (Alt+Shift+M)`} aria-label={`${look.minimap ? 'Hide' : 'Show'} minimap`}>
          <Icon name="map" size={14} /></ControlButton>}
        <ControlButton onClick={() => setView({ links: !look.links })} title={look.links ? 'Hide links' : 'Show links'} aria-label={look.links ? 'Hide links' : 'Show links'}>
          <Icon name={look.links ? 'link' : 'linkOff'} size={14} /></ControlButton>
      </Controls>
      {look.minimap && !phone && <MiniMap position="bottom-right" style={{ marginBottom: 56 }} pannable zoomable nodeColor="#3a4250" maskColor="rgba(10,12,16,.7)" />}  {/* as ComfyUI's, clear of the Preview button */}
    </ReactFlow>
    <MissingBar />
    {filling && <div className={s.drawing} role="status">Drawing nodes: {wf.nodes.filter(n => shown.has(String(n.id))).length} of {wf.nodes.length}</div>}
    {!wf.nodes.length && <div className={s.empty}><span className="muted">Empty workflow</span>
      <Button onClick={() => addNodeAt(rf.screenToFlowPosition(center(wrap.current)))}>Add node</Button></div>}
  </div>;
}

/** The nodes of a large workflow that are not drawn yet (opening.ts): one light layer of plain boxes, each of its
 *  node's size where the node will be, with its title. They are not React Flow's nodes: hundreds of them cost nothing. */
const ToCome = memo(function ToCome({ wf, shown }: { wf: Workflow; shown: ReadonlySet<string> }) {
  return <div className={s.toComeAll} aria-hidden>
    {wf.nodes.filter(n => !shown.has(String(n.id))).map(n => {
      const [x, y] = xy(n.pos), [w, h] = wh(n.size);
      return <div key={n.id} className={s.toCome} style={{ left: x, top: y - TITLE, width: w, height: h + TITLE }}><span>{n.title ?? n.type}</span></div>;
    })}
  </div>;
});

/** A node's box as drawn: x, y, width, height. */
