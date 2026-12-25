// The canvas's toolbar, its menus and its tabs. Its keys are commands (commands.ts).
import { useFind } from '../../app/find';
import { K } from '../../api/keys';
import { useEffect } from 'react';
import { useReactFlow } from '@xyflow/react';
import { client, ok } from '../../api/client';
import { queryClient, useCanvasNodes } from '../../api/queries';
import { Button, IconButton, NumberField, ProgressBar, QueueButton, TabStrip, Tip, moveEntries, showMenu, showMenuAt, type MenuEntry } from '../../ui';
import { BYPASSED, type CanvasWidget, MUTED, type NodeDef, type Workflow } from './doc';
import { clearWorkflow, close, closeTabs, deleteSaved, download, duplicateTab, openNew, openSaved, pickFile, rename, run, save, saveAs, saveAsTemplate, stop } from './actions';
import { addGroupAt, alignNodes, canPaste, convertToSubgraph, copyNodes, deleteNodes, drawn, duplicate, groupNodes, leave, pasteNodes, targets, toggleFlag, toggleMode } from './menus';
import { addMenu, VIRTUAL } from './adding';
import { Templates } from './Templates';
import { canvas, graph, redo, undo, orderTabs, switchTab, useCanvas, useTabs } from './store';
import { definitions, graphAt } from './subgraph';
import s from './Canvas.module.css';
import { addNodeAt, boxOf, live, reloadNodes, viewCenter } from './live';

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
    { id: 'canvas.new', label: 'New', run: openNew },
    { id: 'canvas.open_file', label: 'From file...', title: 'JSON, or a PNG with a workflow', run: pickFile },
    { id: 'canvas.templates', label: 'Templates...', run: () => canvas().set({ templates: true }) },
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
    { id: 'canvas.save', label: 'Save', run: on(save) },
    { id: 'canvas.save_as', label: 'Save as...', run: on(saveAs) },
    { label: 'Export', run: on(download) },
    '-',
    { label: 'Clear workflow', run: on(clearWorkflow) },
    ...(saved ? [{ label: 'Delete...', danger: true, run: on(deleteSaved) }] : []),
    '-',
    ...moveEntries(order, id, orderTabs),
    { label: 'Close tab', run: () => void close(id) },
    { label: 'Close tabs to the left', disabled: at <= 0, run: () => void closeTabs(order.slice(0, at)) },
    { label: 'Close tabs to the right', disabled: at >= order.length - 1, run: () => void closeTabs(order.slice(at + 1)) },
    { label: 'Close other tabs', disabled: order.length < 2, run: () => void closeTabs(order.filter(x => x !== id)) },
  ]);
}

/** The canvas's own menu (a right click on empty canvas), as ComfyUI's: add a node there (by category), add a group
 * there, paste there; with several nodes selected, what can be done to them together. */
export function canvasMenu(at: { x: number; y: number }, info: ReturnType<typeof useCanvasNodes>['data']): MenuEntry[] {
  const defs = [...Object.values(info?.nodes ?? {}) as unknown as NodeDef[], ...VIRTUAL], widgets = (info?.widgets ?? {}) as Record<string, CanvasWidget[]>;
  const picked = canvas().picked;
  return [
    { label: 'Add node', sub: addMenu(defs, at, widgets) },
    { id: 'canvas.add', label: 'Search nodes...', run: () => addNodeAt(at) },
    { label: 'Add group', run: () => addGroupAt(at.x, at.y) },
    { id: 'canvas.paste', label: 'Paste', disabled: !canPaste(), run: () => pasteNodes([at.x, at.y]) },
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
    { id: 'canvas.undo', label: 'Undo', disabled: !past.length, run: undo },
    { id: 'canvas.redo', label: 'Redo', disabled: !future.length, run: redo },
    '-',
    { id: 'canvas.copy', label: 'Copy', disabled: !n, run: () => copyNodes(targets()) },
    { id: 'canvas.paste', label: 'Paste', disabled: !canPaste(), run: () => pasteNodes(at()) },
    { id: 'canvas.paste_inputs', label: 'Paste with inputs', disabled: !canPaste(), run: () => pasteNodes(at(), true) },
    { id: 'canvas.duplicate', label: 'Duplicate', disabled: !n, run: () => duplicate(targets()) },
    { id: 'canvas.group', label: 'Group', disabled: !n, run: () => groupNodes(targets(), box) },
    { id: 'canvas.subgraph', label: 'Convert to subgraph', disabled: !n, run: () => convertToSubgraph(targets()) },
    '-',
    { id: 'canvas.select_all', label: 'Select all', run: () => canvas().set({ picked: graph().nodes.map(x => x.id) }) },
    { id: 'canvas.fit', label: 'Fit view', run: () => live.view?.fit() },
    { id: 'canvas.reload', label: 'Reload nodes', run: reloadNodes },
    { id: 'canvas.mute', label: 'Mute', disabled: !n, run: () => toggleMode(targets(), MUTED) },
    { id: 'canvas.collapse', label: 'Collapse', disabled: !n, run: () => toggleFlag(targets(), 'collapsed') },
    { id: 'canvas.pin', label: 'Pin', disabled: !n, run: () => toggleFlag(targets(), 'pinned') },
    { id: 'canvas.bypass', label: 'Bypass', disabled: !n, run: () => toggleMode(targets(), BYPASSED) },
    { id: 'canvas.delete', label: n > 1 ? `Delete ${n} nodes` : 'Delete', danger: true, disabled: !n, run: () => deleteNodes(targets()) },
  ]);
}

export function Tools() {
  const name = useCanvas(c => c.name), dirty = useCanvas(c => c.dirty), inside = useCanvas(c => c.path.length > 0);
  const canUndo = useCanvas(c => c.past.length > 0), canRedo = useCanvas(c => c.future.length > 0);
  const rf = useReactFlow();
  const at = (): [number, number] => { const p = rf.screenToFlowPosition(viewCenter()); return [p.x, p.y]; };
  useFind('canvas', () => { const [x, y] = at(); addNodeAt({ x, y }); });  // Ctrl+F: the node search, where the view is
  const box = boxOf(rf);
  useEffect(() => { live.groupKey = () => groupNodes(targets(), box); live.center = at; drawn.box = box;
    // the selected nodes and links, as React Flow removes them; false: nothing is selected
    live.remove = () => { const nodes = rf.getNodes().filter(n => n.selected), edges = rf.getEdges().filter(e => e.selected); if (!nodes.length && !edges.length) return false; void rf.deleteElements({ nodes, edges }); };
    return () => { live.groupKey = null; live.center = null; live.remove = null; drawn.box = null; }; });
  return <>
    <Button data-canvas-open onClick={e => openMenu(e.currentTarget)}>Open</Button>
    <Button onClick={save} disabled={!dirty && !!name}>Save</Button>
    <Button onClick={saveAs}>Save as...</Button>
    <Button onClick={e => showMenuAt(e.currentTarget, [{ label: 'Download', title: 'The workflow file', run: download },
      { label: 'Save as template...', run: saveAsTemplate }])}>Export</Button>
    <span className={s.sep} />
    <IconButton icon="undo" label="Undo" command="canvas.undo" disabled={!canUndo} onClick={undo} />
    <IconButton icon="redo" label="Redo" command="canvas.redo" disabled={!canRedo} onClick={redo} />
    <Button onClick={e => editMenu(e.currentTarget, at, box)}>Edit</Button>
    <Button onClick={() => { const [x, y] = at(); addNodeAt({ x, y }); }}>Add node</Button>
    {inside && <Crumbs />}
    <span className={s.spacer} />
    <RunState />
    <RunCount />
    <QueueButton label="Run" commands={RUN} minWidth={90} onQueue={front => void run(front)} />
  </>;
}

const RUN = { end: 'canvas.run', top: 'canvas.run_top' };

function RunCount() {
  const count = useCanvas(c => c.count);
  return <Tip label="Runs per Run"><NumberField kind="count" size="sm" w={72} aria-label="Runs" prefix="×" value={count}
    onChange={v => canvas().set({ count: Math.max(1, Math.min(100, Number(v) || 1)) })} /></Tip>;
}

export function TemplatesHost() {
  const open = useCanvas(c => c.templates);
  return <Templates opened={open} onClose={() => canvas().set({ templates: false })} />;
}

/** The open workflows, one tab each. */
export function Strip() {
  const tabs = useTabs(), active = useCanvas(c => c.id);
  return <TabStrip active={active} onPick={switchTab} onClose={id => void close(id)} onNew={() => void openNew()} onMenu={tabMenu} onOrder={orderTabs} onRename={id => { switchTab(id); void rename(); }}
    tabs={tabs.map(t => ({ id: t.id, label: t.name?.replace(/\.json$/, '') ?? 'Untitled', dirty: t.dirty }))} />;
}
