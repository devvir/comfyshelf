// What can be done to nodes: on the selection (or the node whose menu it is): rename, mute, bypass, copy,
// duplicate, delete; and pasting.
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { ask, askText, type MenuEntry } from '../../ui';
import { definitions, graphAt, removeIO, renameIO, toSubgraph, unpack } from './subgraph';
import type { Group } from './doc';
import { BYPASSED, copyOf, MUTED, paste, remove, setNode, xy, type Clip } from './doc';
import { canvas, commit, commitGraph, edit, graph, prepared } from './store';

/** The nodes an action is for: the selection if it holds this one (or none is named), else just it. */
export function targets(id?: number): number[] {
  const { picked } = canvas();
  return id == null ? picked : picked.includes(id) ? picked : [id];
}

export function toggleMode(ids: number[], mode: number) {
  if (!ids.length) return;
  const g = graph(), all = ids.every(id => g.nodes.find(n => n.id === id)?.mode === mode);
  edit(w => ids.reduce((x, id) => setNode(x, id, { mode: all ? 0 : mode }), w));
}

/** Collapse (a node as its title only) or pin (it stays where it is): on for all, or off when all have it. */
export function toggleFlag(ids: number[], flag: 'collapsed' | 'pinned') {
  if (!ids.length) return;
  const g = graph(), all = ids.every(id => g.nodes.find(n => n.id === id)?.flags?.[flag]);
  edit(w => ids.reduce((x, id) => { const n = x.nodes.find(y => y.id === id); return n ? setNode(x, id, { flags: { ...n.flags, [flag]: !all } }) : x; }, w));
}

export function deleteNodes(ids: number[]) {
  if (!ids.length) return;
  edit(w => remove(w, ids));
  canvas().set({ picked: [] });
}

export function duplicate(ids: number[]) {
  if (!ids.length) return;
  const wf = prepared(), clip = copyOf(wf, ids);
  const x = Math.min(...clip.nodes.map(n => xy(n.pos)[0])), y = Math.min(...clip.nodes.map(n => xy(n.pos)[1]));
  const [next, made] = paste(wf, clip, [x + 30, y + 30]);
  commitGraph(next, '', { picked: made });
}

// the clipboard: kept where other tabs of the page find it too
const CLIP = 'comfyshelf-canvas-clipboard';

export function copyNodes(ids: number[]) {
  if (!ids.length) return;
  try { localStorage.setItem(CLIP, JSON.stringify(copyOf(graph(), ids))); } catch { /* full: nothing copied */ }
}

export function pasteNodes(at: [number, number], keepInputs = false) {
  let clip: Clip | null = null;
  try { clip = JSON.parse(localStorage.getItem(CLIP) || 'null'); } catch { clip = null; }
  if (!clip?.nodes?.length) return;
  const [next, made] = paste(prepared(), clip, at, keepInputs);
  commitGraph(next, '', { picked: made });
}

export const canPaste = () => { try { return !!localStorage.getItem(CLIP); } catch { return false; } };

async function rename(id: number) {
  const n = graph().nodes.find(x => x.id === id);
  if (!n) return;
  const t = await askText({ title: 'Rename node', action: 'Rename', input: { label: 'Title', value: n.title || n.type } });
  if (t != null) edit(w => setNode(w, id, { title: t === n.type ? undefined : t }));
}

// ComfyUI's colours (litegraph's node_colors): a node's title and body; a group's
export const COLORS: Record<string, { color: string; bgcolor: string; groupcolor: string }> = {
  red: { color: '#322', bgcolor: '#533', groupcolor: '#A88' }, brown: { color: '#332922', bgcolor: '#593930', groupcolor: '#b06634' },
  green: { color: '#232', bgcolor: '#353', groupcolor: '#8A8' }, blue: { color: '#223', bgcolor: '#335', groupcolor: '#88A' },
  pale_blue: { color: '#2a363b', bgcolor: '#3f5159', groupcolor: '#3f789e' }, cyan: { color: '#233', bgcolor: '#355', groupcolor: '#8AA' },
  purple: { color: '#323', bgcolor: '#535', groupcolor: '#a1309b' }, yellow: { color: '#432', bgcolor: '#653', groupcolor: '#b58b2a' },
  black: { color: '#222', bgcolor: '#000', groupcolor: '#444' },
};
const colorName = (k: string) => k.replace('_', ' ').replace(/^./, c => c.toUpperCase());

function colorNodes(ids: number[], k: string | null) {
  edit(w => ids.reduce((x, id) => setNode(x, id, k ? { color: COLORS[k].color, bgcolor: COLORS[k].bgcolor } : { color: undefined, bgcolor: undefined }), w));
}

// ---------------------------------------------------------------- subgraphs
/** Into a subgraph instance (its definition shown). */
export const enter = (id: number) => { const c = canvas(); c.set({ path: [...c.path, id], picked: [], opened: c.opened + 1 }); };
/** Out to a level: 0 the workflow, 1 the first subgraph entered... */
export const leave = (depth: number) => { const c = canvas(); c.set({ path: c.path.slice(0, depth), picked: [], opened: c.opened + 1 }); };

export function convertToSubgraph(ids: number[]) {
  if (!ids.length) return;
  prepared();
  const r = toSubgraph(canvas().wf, canvas().path, ids);
  if (r) commit(r[0], '', { picked: [r[1]] });
}

type Layouts = Record<string, components['schemas']['CanvasWidget'][]>;
export function unpackSubgraph(id: number) {
  const layouts = (queryClient.getQueryData(['canvas-nodes']) as { widgets: Layouts } | undefined)?.widgets ?? {};
  const r = unpack(canvas().wf, canvas().path, id, (n, name) => (layouts[n.type] ?? []).findIndex(w => w.input === name));
  if (r) commit(r[0], '', { picked: r[1] });
}

/** The subgraph shown: its id (null at the workflow's own level). */
const shownDef = (): string | null => {
  const { wf, path } = canvas();
  if (!path.length) return null;
  const parent = graphAt(wf, path.slice(0, -1));
  return parent?.nodes.find(n => n.id === path.at(-1))?.type ?? null;
};

export function ioMenu(kind: 'inputs' | 'outputs'): MenuEntry[] {
  const id = shownDef(), slots = id ? definitions(canvas().wf).get(id)?.[kind] ?? [] : [];
  if (!id) return [];
  return slots.flatMap((x, k) => [
    { h: x.label || x.name },
    { label: 'Rename...', run: async () => {
      const t = await askText({ title: `Rename ${kind === 'inputs' ? 'input' : 'output'}`, action: 'Rename', input: { label: 'Name', value: x.name } });
      if (t) commit(renameIO(canvas().wf, id, kind, k, t));
    } },
    { label: 'Remove...', danger: true, run: async () => {
      if (await ask({ title: `Remove ${x.name}?`, message: 'Its links go too, here and on every instance.', action: 'Remove', danger: true })) commit(removeIO(canvas().wf, id, kind, k));
    } },
  ]);
}

export function nodeMenu(id: number): MenuEntry[] {
  const ids = targets(id), n = ids.length, node = graph().nodes.find(x => x.id === id);
  const many = n > 1 ? ` ${n} nodes` : '', isSub = !!node && definitions(canvas().wf).has(node.type);
  return [
    ...(isSub && n === 1 ? [{ label: 'Open subgraph', run: () => enter(id) }, { label: 'Unpack subgraph', run: () => unpackSubgraph(id) }, '-' as const] : []),
    ...(n === 1 ? [{ label: 'Rename...', run: () => rename(id) }] : []),
    { label: `Mute${many}`, title: 'Ctrl+M', on: node?.mode === MUTED, run: () => toggleMode(ids, MUTED) },
    { label: `Bypass${many}`, title: 'Ctrl+B', on: node?.mode === BYPASSED, run: () => toggleMode(ids, BYPASSED) },
    { label: `Collapse${many}`, title: 'Alt+C', on: !!node?.flags?.collapsed, run: () => toggleFlag(ids, 'collapsed') },
    { label: `Pin${many}`, title: 'P', on: !!node?.flags?.pinned, run: () => toggleFlag(ids, 'pinned') },
    { label: `Copy${many}`, title: 'Ctrl+C', run: () => copyNodes(ids) },
    { label: `Duplicate${many}`, title: 'Ctrl+D', run: () => duplicate(ids) },
    { label: `Convert${many || ''} to subgraph`, title: 'Ctrl+Shift+E', run: () => convertToSubgraph(ids) },
    { label: 'Colour', sub: [{ label: 'None', on: !node?.bgcolor, run: () => colorNodes(ids, null) },
      ...Object.keys(COLORS).map(k => ({ label: colorName(k), on: node?.bgcolor === COLORS[k].bgcolor, run: () => colorNodes(ids, k) }))] },
    '-',
    { label: `Delete${many}`, title: 'Delete', danger: true, run: () => deleteNodes(ids) },
  ];
}

// ---------------------------------------------------------------- groups
const setGroup = (i: number, p: Partial<Group> | null) => edit(w => ({
  ...w, groups: p ? (w.groups ?? []).map((g, k) => k === i ? { ...g, ...p } : g) : (w.groups ?? []).filter((_, k) => k !== i) }));

/** A group around nodes (their boxes on the canvas: sizes as drawn). */
export function groupNodes(ids: number[], box: (id: number) => [number, number, number, number] | null) {
  const boxes = ids.map(box).filter(Boolean) as [number, number, number, number][];
  if (!boxes.length) return;
  const x = Math.min(...boxes.map(b => b[0])) - 10, y = Math.min(...boxes.map(b => b[1])) - 44;
  const r = Math.max(...boxes.map(b => b[0] + b[2])) + 10, bottom = Math.max(...boxes.map(b => b[1] + b[3])) + 10;
  edit(w => ({ ...w, groups: [...(w.groups ?? []), { title: 'Group', bounding: [x, y, r - x, bottom - y], color: COLORS.pale_blue.groupcolor }] }));
}

export function groupMenu(i: number): MenuEntry[] {
  const g = graph().groups?.[i];
  return [
    { label: 'Rename...', run: async () => {
      const t = await askText({ title: 'Rename group', action: 'Rename', input: { label: 'Title', value: g?.title ?? '' } });
      if (t != null) setGroup(i, { title: t });
    } },
    { label: 'Colour', sub: Object.keys(COLORS).map(k => ({ label: colorName(k), on: g?.color === COLORS[k].groupcolor, run: () => setGroup(i, { color: COLORS[k].groupcolor }) })) },
    '-',
    { label: 'Remove group', title: 'The nodes stay', danger: true, run: () => setGroup(i, null) },
  ];
}
