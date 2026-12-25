// The canvas's commands. Their keys are ComfyUI's own where it has some, so what is known from its page works here.
import type { Command } from '../../app/commands';
import { duplicateTab, clearWorkflow, close, download, openNew, pickFile, run, running, save, saveAs, saveAsTemplate, stop } from './actions';
import { BYPASSED, MUTED } from './doc';
import { addNodeAt, live, reloadNodes, setView } from './live';
import { alignNodes, canPaste, convertToSubgraph, copyNodes, duplicate, enter, leave, pasteNodes, rename, targets, toggleFlag, toggleMode, unpackSubgraph } from './menus';
import { canvas, graph, redo, switchTab, undo } from './store';
import { definitions } from './subgraph';

/** On the selected nodes: with none, the key is not taken (Ctrl+C then copies as anywhere). */
const nodes = (act: (ids: number[]) => unknown) => () => { const ids = targets(); if (!ids.length) return false; act(ids); };
const one = (act: (id: number) => unknown) => () => { const ids = targets(); if (ids.length !== 1) return false; act(ids[0]); };
const subgraph = (act: (id: number) => unknown) => one(id => { const n = graph().nodes.find(x => x.id === id); if (n && definitions(canvas().wf).has(n.type)) act(id); });
const nextTab = (by: 1 | -1) => () => { const all = canvas().order, i = all.indexOf(canvas().id); switchTab(all[(i + by + all.length) % all.length]); };
const installed = () => window.matchMedia('(display-mode: standalone)').matches;
const ifOurs = (act: () => unknown) => (e: KeyboardEvent) => (e.ctrlKey || e.metaKey) && !installed() ? false : act();

const group = (name: string, list: Omit<Command, 'area' | 'group'>[]): Command[] => list.map(c => ({ ...c, group: name, area: 'canvas' }));
export const commands: Command[] = [
  ...group('Run', [
    { id: 'canvas.run', label: 'Run', keys: ['Ctrl+Enter'], also: 'typing', run: () => void run(false) },
    { id: 'canvas.run_top', label: 'Run at the top of the queue', keys: ['Ctrl+Shift+Enter', 'Shift+Enter'], also: 'typing',
      run: e => { if (!(e.ctrlKey || e.metaKey) && (e.target as Element).closest?.('input, textarea, [contenteditable]')) return false; void run(true); } },
    { id: 'canvas.stop', label: 'Cancel the run', keys: ['Ctrl+Alt+Enter'], also: 'typing', run: () => running() ? void stop() : false },
  ]),
  ...group('Workflow', [
    { id: 'canvas.save', label: 'Save', keys: ['Ctrl+S'], also: 'typing', run: () => void save() },
    { id: 'canvas.save_as', label: 'Save as', keys: ['Ctrl+Shift+S'], also: 'typing', run: () => void saveAs() },
    { id: 'canvas.open', label: 'Open', keys: ['Ctrl+O'], also: 'typing', run: () => document.querySelector<HTMLElement>('[data-canvas-open]')?.click() },
    { id: 'canvas.open_file', label: 'Open from a file', run: pickFile },
    { id: 'canvas.templates', label: 'Templates', keys: ['T'], run: () => canvas().set({ templates: true }) },
    { id: 'canvas.new', label: 'New workflow', keys: ['Alt+T', 'Ctrl+T'], run: ifOurs(() => void openNew()) },
    { id: 'canvas.close', label: 'Close the workflow', keys: ['Alt+W', 'Ctrl+W'], run: ifOurs(() => void close(canvas().id)) },
    { id: 'canvas.next', label: 'Next workflow', keys: ['Alt+PageDown'], run: nextTab(1) },
    { id: 'canvas.previous', label: 'Previous workflow', keys: ['Alt+PageUp'], run: nextTab(-1) },
    { id: 'canvas.duplicate_tab', label: 'Duplicate the workflow', run: () => void duplicateTab() },
    { id: 'canvas.download', label: 'Download the workflow file', run: download },
    { id: 'canvas.template', label: 'Save as template', run: () => void saveAsTemplate() },
    { id: 'canvas.clear', label: 'Clear the workflow', run: clearWorkflow },
  ]),
  ...group('Edit', [
    { id: 'canvas.undo', label: 'Undo', keys: ['Ctrl+Z'], run: undo },
    { id: 'canvas.redo', label: 'Redo', keys: ['Ctrl+Y', 'Ctrl+Shift+Z'], run: redo },
    { id: 'canvas.add', label: 'Add node', keys: ['N'], run: () => { const [x, y] = live.pointer ?? live.center?.() ?? [0, 0]; addNodeAt({ x, y }); } },
    { id: 'canvas.copy', label: 'Copy', keys: ['Ctrl+C'], run: nodes(copyNodes) },
    { id: 'canvas.paste', label: 'Paste', keys: ['Ctrl+V'], run: () => canPaste() ? pasteNodes(live.pointer ?? [0, 0]) : false },
    { id: 'canvas.paste_inputs', label: 'Paste with inputs', keys: ['Ctrl+Shift+V'], run: () => canPaste() ? pasteNodes(live.pointer ?? [0, 0], true) : false },
    { id: 'canvas.duplicate', label: 'Duplicate', keys: ['Ctrl+D'], run: () => duplicate(targets()) },
    { id: 'canvas.select_all', label: 'Select all', keys: ['Ctrl+A'], run: () => canvas().set({ picked: graph().nodes.map(n => n.id) }) },
    { id: 'canvas.delete', label: 'Delete', keys: ['Delete', 'Backspace'], run: () => live.remove?.() ?? false },
  ]),
  ...group('Selected nodes', [
    { id: 'canvas.rename', label: 'Rename', keys: ['F2'], run: one(id => void rename(id)) },
    { id: 'canvas.bypass', label: 'Bypass', keys: ['Ctrl+B'], run: () => toggleMode(targets(), BYPASSED) },
    { id: 'canvas.mute', label: 'Mute', keys: ['Ctrl+M'], run: () => toggleMode(targets(), MUTED) },
    { id: 'canvas.collapse', label: 'Collapse', keys: ['Alt+C'], run: () => toggleFlag(targets(), 'collapsed') },
    { id: 'canvas.pin', label: 'Pin', keys: ['P'], run: () => toggleFlag(targets(), 'pinned') },
    { id: 'canvas.group', label: 'Group', keys: ['Ctrl+G'], run: () => live.groupKey?.() },
    { id: 'canvas.subgraph', label: 'Convert to subgraph', keys: ['Ctrl+Shift+E'], run: () => convertToSubgraph(targets()) },
    { id: 'canvas.enter', label: 'Open the subgraph', run: subgraph(enter) },
    { id: 'canvas.leave', label: 'Leave the subgraph', run: () => canvas().path.length ? leave(canvas().path.length - 1) : false },
    { id: 'canvas.unpack', label: 'Unpack the subgraph', run: subgraph(unpackSubgraph) },
    ...(['left', 'right', 'top', 'bottom'] as const).map(side => ({ id: `canvas.align_${side}`, label: `Align ${side}`, run: nodes(ids => alignNodes(ids, side)) })),
  ]),
  ...group('View', [
    { id: 'canvas.fit', label: 'Fit the view', keys: ['.'], run: () => live.view?.fit() },
    { id: 'canvas.zoom_in', label: 'Zoom in', keys: ['Alt+=', 'Alt++'], run: () => live.view?.zoom(1) },
    { id: 'canvas.zoom_out', label: 'Zoom out', keys: ['Alt+-'], run: () => live.view?.zoom(-1) },
    { id: 'canvas.hand', label: 'Hand tool', keys: ['H'], run: () => setView({ hand: true }) },
    { id: 'canvas.select', label: 'Select tool', keys: ['V'], run: () => setView({ hand: false }) },
    { id: 'canvas.minimap', label: 'Minimap', keys: ['Alt+Shift+M'], run: () => setView({ minimap: !canvas().view.minimap }) },
    { id: 'canvas.reload', label: 'Reload nodes', keys: ['R'], run: reloadNodes },
  ]),
];
