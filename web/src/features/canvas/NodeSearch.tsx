// Adding a node: type to find it (name, display name, category); ↑↓ and Enter, or click. Opened from a
// link dropped on empty canvas, it lists only nodes that take that link, and wires it in.
import { useMemo, useState } from 'react';
import { useCanvasNodes } from '../../api/queries';
import { Clickable, Dialog, TextField } from '../../ui';
import { add, connect, fits, floor, inputSpecs, specType, type NodeDef } from './doc';
import { definitions, graphAt, place } from './subgraph';
import { canvas, commitGraph, prepared, useCanvas } from './store';
import s from './Canvas.module.css';

const VIRTUAL: NodeDef[] = [
  { name: 'Note', display_name: 'Note', category: 'utils' },
  { name: 'Reroute', display_name: 'Reroute', category: 'utils' },
];

function score(d: NodeDef, words: string[]): number {
  const name = d.name.toLowerCase(), disp = (d.display_name ?? '').toLowerCase(), all = `${name} ${disp} ${(d.category ?? '').toLowerCase()}`;
  if (!words.every(w => all.includes(w))) return -1;
  const q = words.join(' ');
  return (disp === q || name === q ? 100 : 0) + (disp.startsWith(q) || name.startsWith(q) ? 50 : 0) - disp.length / 100;
}

export function NodeSearch() {
  const at = useCanvas(c => c.search);
  const { data } = useCanvasNodes();
  const [q, setQ] = useState(''), [i, setI] = useState(0);
  const wf = useCanvas(c => c.wf), path = useCanvas(c => c.path);
  // the workflow's subgraphs too (not one that holds the canvas shown: it would hold itself)
  const subs = useMemo(() => {
    const open = new Set(path.map((id, i) => graphAt(wf, path.slice(0, i))?.nodes.find(n => n.id === id)?.type));
    return [...definitions(wf).values()].filter(d => !open.has(d.id)).map((d): NodeDef => ({
      name: d.id!, display_name: d.name || 'Subgraph', category: 'subgraphs',
      input: { required: Object.fromEntries((d.inputs ?? []).map(io => [io.name, [io.type]])) }, output: (d.outputs ?? []).map(o => o.type) }));
  }, [wf, path]);
  const defs = useMemo(() => [...subs, ...Object.values((data?.nodes ?? {}) as unknown as Record<string, NodeDef>), ...VIRTUAL], [data, subs]);
  const list = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean), from = at?.from;
    return defs.filter(d => !from || inputSpecs(d).some(([, sp]) => fits(specType(sp), from.type)) || (d.name === 'Reroute'))
      .map(d => [d, score(d, words)] as const).filter(([, sc]) => sc >= 0)
      .sort((a, b) => b[1] - a[1] || (a[0].display_name ?? a[0].name).localeCompare(b[0].display_name ?? b[0].name))
      .slice(0, 60).map(([d]) => d);
  }, [defs, q, at]);
  const close = () => { canvas().set({ search: null }); setQ(''); setI(0); };

  const pick = (d: NodeDef) => {
    if (!at || !data) return;
    const g = prepared(), pos: [number, number] = [at.x, at.y], sub = definitions(canvas().wf).get(d.name);
    const [next, id] = sub ? place(g, sub, pos, Math.max(floor.node, ...g.nodes.map(n => n.id)) + 1)
      : d.name === 'Reroute' ? add(g, d.name, { name: 'Reroute', output: ['*'], input: { required: { '': ['*'] } } }, [], pos)
      : add(g, d.name, d, data.widgets[d.name] ?? [], pos);
    let out = next;
    if (d.name === 'Note') out = { ...out, nodes: out.nodes.map(n => n.id === id ? { ...n, inputs: [], outputs: [], widgets_values: [''] } : n) };
    if (at.from) {
      const target = d.name === 'Reroute' ? '' : inputSpecs(d).find(([, sp]) => fits(specType(sp), at.from!.type))?.[0];
      if (target != null) out = connect(out, at.from.node, at.from.slot, id, target, d.name === 'Reroute' || sub ? undefined : d);
    }
    commitGraph(out, '', { picked: [id] });
    close();
  };

  return <Dialog opened={!!at} onClose={close} title={at?.from ? `Add a node for ${at.from.type}` : 'Add a node'} size={520}>
    <TextField data-autofocus placeholder="Search nodes" value={q} onChange={v => { setQ(v); setI(0); }}
      onKeyDown={e => {
        if (e.key === 'ArrowDown') { e.preventDefault(); setI(x => Math.min(list.length - 1, x + 1)); }
        else if (e.key === 'ArrowUp') { e.preventDefault(); setI(x => Math.max(0, x - 1)); }
        else if (e.key === 'Enter' && list[i]) { e.preventDefault(); pick(list[i]); }
      }} />
    <div className={s.found} role="listbox" aria-label="Nodes">
      {list.map((d, k) => <Clickable key={d.name} role="option" aria-selected={k === i} className={s.foundRow} onMouseEnter={() => setI(k)} onClick={() => pick(d)}>
        <span>{d.display_name || d.name}</span><span className="muted">{d.category}</span>
      </Clickable>)}
      {!list.length && <div className="muted">No nodes match</div>}
    </div>
  </Dialog>;
}
