// What can be done to nodes: on the selection (or the node whose menu it is): rename, mute, bypass,
// duplicate, delete.
import { askText, type MenuEntry } from '../../ui';
import { BYPASSED, MUTED, remove, setNode, type Workflow } from './doc';
import { canvas, edit } from './store';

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
  const { wf } = canvas();
  let next: Workflow = wf, last = Math.max(wf.last_node_id ?? 0, ...wf.nodes.map(n => n.id));
  const made: number[] = [];
  for (const id of ids) {
    const n = wf.nodes.find(x => x.id === id);
    if (!n) continue;
    const copy = structuredClone(n);
    copy.id = ++last;
    const p = Array.isArray(n.pos) ? n.pos : [n.pos[0], n.pos[1]];
    copy.pos = [p[0] + 30, p[1] + 30];
    copy.inputs?.forEach(i => { i.link = null; });
    copy.outputs?.forEach(o => { o.links = []; });
    next = { ...next, last_node_id: last, nodes: [...next.nodes, copy] };
    made.push(copy.id);
  }
  canvas().set({ wf: next, dirty: true, picked: made });
}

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
    { label: `Duplicate${many}`, title: 'Ctrl+D', run: () => duplicate(ids) },
    '-',
    { label: `Delete${many}`, title: 'Delete', danger: true, run: () => deleteNodes(ids) },
  ];
}
