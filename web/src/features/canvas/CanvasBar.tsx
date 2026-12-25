// The canvas's toolbar, its menus, its tabs and its keys.
import { useFind } from '../../app/find';
import { K } from '../../api/keys';
import { useEffect } from 'react';
import { useReactFlow } from '@xyflow/react';
import { client, ok } from '../../api/client';
import { queryClient, useCanvasNodes } from '../../api/queries';
import { asking, Button, IconButton, NumberField, ProgressBar, QueueButton, TabStrip, Tip, moveEntries, showMenu, showMenuAt, type MenuEntry } from '../../ui';
import { BYPASSED, type CanvasWidget, MUTED, type NodeDef, type Workflow } from './doc';
import { clearWorkflow, close, closeTabs, deleteSaved, download, duplicateTab, openNew, openSaved, pickFile, rename, run, save, saveAs, saveAsTemplate, stop } from './actions';
import { addGroupAt, alignNodes, canPaste, convertToSubgraph, copyNodes, deleteNodes, drawn, duplicate, groupNodes, leave, pasteNodes, targets, toggleFlag, toggleMode } from './menus';
import { addMenu, VIRTUAL } from './adding';
import { Templates } from './Templates';
import { canvas, graph, redo, undo, orderTabs, switchTab, useCanvas, useTabs } from './store';
import { definitions, graphAt } from './subgraph';
import s from './Canvas.module.css';
import { addNodeAt, boxOf, live, reloadNodes, setView, viewCenter } from './live';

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
    { label: 'Fit view', title: '.', run: () => live.view?.fit() },
    { label: 'Reload nodes', title: 'R', run: reloadNodes },
    { label: 'Mute', title: 'Ctrl+M', disabled: !n, run: () => toggleMode(targets(), MUTED) },
    { label: 'Collapse', title: 'Alt+C', disabled: !n, run: () => toggleFlag(targets(), 'collapsed') },
    { label: 'Pin', title: 'P', disabled: !n, run: () => toggleFlag(targets(), 'pinned') },
    { label: 'Bypass', title: 'Ctrl+B', disabled: !n, run: () => toggleMode(targets(), BYPASSED) },
    { label: n > 1 ? `Delete ${n} nodes` : 'Delete', title: 'Delete', danger: true, disabled: !n, run: () => deleteNodes(targets()) },
  ]);
}

export function Tools() {
  const name = useCanvas(c => c.name), dirty = useCanvas(c => c.dirty), inside = useCanvas(c => c.path.length > 0);
  const canUndo = useCanvas(c => c.past.length > 0), canRedo = useCanvas(c => c.future.length > 0);
  const rf = useReactFlow();
  const at = (): [number, number] => { const p = rf.screenToFlowPosition(viewCenter()); return [p.x, p.y]; };
  useFind('canvas', () => { const [x, y] = at(); addNodeAt({ x, y }); });  // Ctrl+F: the node search, where the view is
  const box = boxOf(rf);
  useEffect(() => { live.groupKey = () => groupNodes(targets(), box); drawn.box = box; return () => { live.groupKey = null; drawn.box = null; }; });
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
export function useKeys() {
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
      else if (e.altKey && (e.key === '=' || e.key === '+')) { e.preventDefault(); live.view?.zoom(1); }
      else if (e.altKey && e.key === '-') { e.preventDefault(); live.view?.zoom(-1); }
      else if (!mod && !e.altKey && k === 'p') { e.preventDefault(); toggleFlag(targets(), 'pinned'); }
      else if (!mod && !e.altKey && e.key === '.') { e.preventDefault(); live.view?.fit(); }
      else if (!mod && !e.altKey && k === 'r') { e.preventDefault(); reloadNodes(); }
      else if (!mod && !e.altKey && k === 'h') { e.preventDefault(); setView({ hand: true }); }
      else if (!mod && !e.altKey && k === 'v') { e.preventDefault(); setView({ hand: false }); }
      else if (e.altKey && e.shiftKey && k === 'm') { e.preventDefault(); setView({ minimap: !canvas().view.minimap }); }
      else if (mod && k === 'm') { e.preventDefault(); toggleMode(targets(), MUTED); }
      else if (mod && k === 'b') { e.preventDefault(); toggleMode(targets(), BYPASSED); }
      else if (mod && e.shiftKey && k === 'e') { e.preventDefault(); convertToSubgraph(targets()); }
      else if (mod && k === 'g') { e.preventDefault(); live.groupKey?.(); }
      else if (mod && k === 'd') { e.preventDefault(); duplicate(targets()); }
      else if (mod && k === 'a') { e.preventDefault(); canvas().set({ picked: graph().nodes.map(n => n.id) }); }
      else if (mod && (k === 'y' || k === 'z' && e.shiftKey)) { e.preventDefault(); redo(); }
      else if (mod && k === 'z') { e.preventDefault(); undo(); }
      else if (mod && k === 'c') { if (canvas().picked.length) { e.preventDefault(); copyNodes(targets()); } }
      else if (mod && k === 'v') { e.preventDefault(); pasteNodes(live.pointer ?? [0, 0], e.shiftKey); }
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
