// What can be done to nodes: on the selection (or the node whose menu it is): rename, mute, bypass, copy,
// duplicate, delete; and pasting.
import { askText, type MenuEntry } from '../../ui';
import type { Group } from './doc';
import { BYPASSED, copyOf, MUTED, paste, remove, setNode, xy, type Clip } from './doc';
import { canvas, commit, edit } from './store';

/** The nodes an action is for: the selection if it holds this one (or none is named), else just it. */
export function targets(id?: number): number[] {
  const { picked } = canvas();
  return id == null ? picked : picked.includes(id) ? picked : [id];
}

export function toggleMode(ids: number[], mode: number) {
  if (!ids.length) return;
  const { wf } = canvas(), all = ids.every(id => wf.nodes.find(n => n.id === id)?.mode === mode);
  edit(w => ids.reduce((x, id) => setNode(x, id, { mode: all ? 0 : mode }), w));
}

export function deleteNodes(ids: number[]) {
  if (!ids.length) return;
  edit(w => remove(w, ids));
  canvas().set({ picked: [] });
}

export function duplicate(ids: number[]) {
  if (!ids.length) return;
  const { wf } = canvas(), clip = copyOf(wf, ids);
  const x = Math.min(...clip.nodes.map(n => xy(n.pos)[0])), y = Math.min(...clip.nodes.map(n => xy(n.pos)[1]));
  const [next, made] = paste(wf, clip, [x + 30, y + 30]);
  commit(next, '', { picked: made });
}

// the clipboard: kept where other tabs of the page find it too
const CLIP = 'comfyshelf-canvas-clipboard';

export function copyNodes(ids: number[]) {
  if (!ids.length) return;
  try { localStorage.setItem(CLIP, JSON.stringify(copyOf(canvas().wf, ids))); } catch { /* full: nothing copied */ }
}

export function pasteNodes(at: [number, number], keepInputs = false) {
  let clip: Clip | null = null;
  try { clip = JSON.parse(localStorage.getItem(CLIP) || 'null'); } catch { clip = null; }
  if (!clip?.nodes?.length) return;
  const [next, made] = paste(canvas().wf, clip, at, keepInputs);
  commit(next, '', { picked: made });
}

export const canPaste = () => { try { return !!localStorage.getItem(CLIP); } catch { return false; } };

async function rename(id: number) {
  const n = canvas().wf.nodes.find(x => x.id === id);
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

export function nodeMenu(id: number): MenuEntry[] {
  const ids = targets(id), n = ids.length, { wf } = canvas(), node = wf.nodes.find(x => x.id === id);
  const many = n > 1 ? ` ${n} nodes` : '';
  return [
    ...(n === 1 ? [{ label: 'Rename...', run: () => rename(id) }] : []),
    { label: `Mute${many}`, title: 'Ctrl+M', on: node?.mode === MUTED, run: () => toggleMode(ids, MUTED) },
    { label: `Bypass${many}`, title: 'Ctrl+B', on: node?.mode === BYPASSED, run: () => toggleMode(ids, BYPASSED) },
    { label: `Copy${many}`, title: 'Ctrl+C', run: () => copyNodes(ids) },
    { label: `Duplicate${many}`, title: 'Ctrl+D', run: () => duplicate(ids) },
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
  const g = canvas().wf.groups?.[i];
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
