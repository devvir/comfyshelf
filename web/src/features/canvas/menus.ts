// What can be done to nodes: on the selection (or the node whose menu it is): rename, mute, bypass, copy,
// duplicate, delete; and pasting.
import { askText, type MenuEntry } from '../../ui';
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

export function nodeMenu(id: number): MenuEntry[] {
  const ids = targets(id), n = ids.length, { wf } = canvas(), node = wf.nodes.find(x => x.id === id);
  const many = n > 1 ? ` ${n} nodes` : '';
  return [
    ...(n === 1 ? [{ label: 'Rename...', run: () => rename(id) }] : []),
    { label: `Mute${many}`, title: 'Ctrl+M', on: node?.mode === MUTED, run: () => toggleMode(ids, MUTED) },
    { label: `Bypass${many}`, title: 'Ctrl+B', on: node?.mode === BYPASSED, run: () => toggleMode(ids, BYPASSED) },
    { label: `Copy${many}`, title: 'Ctrl+C', run: () => copyNodes(ids) },
    { label: `Duplicate${many}`, title: 'Ctrl+D', run: () => duplicate(ids) },
    '-',
    { label: `Delete${many}`, title: 'Delete', danger: true, run: () => deleteNodes(ids) },
  ];
}
