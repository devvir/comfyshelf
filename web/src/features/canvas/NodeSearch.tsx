// Adding a node: type to find it (name, display name, category); ↑↓ and Enter, or click. Opened from a
// link dropped on empty canvas, it lists only nodes that take that link, and wires it in.
import { useMemo, useState } from 'react';
import { useCanvasNodes } from '../../api/queries';
import { Clickable, Dialog, TextField } from '../../ui';
import { fits, inputSpecs, specType, type CanvasWidget, type NodeDef } from './doc';
import { definitions, graphAt } from './subgraph';
import { canvas, useCanvas } from './store';
import { addNode, VIRTUAL } from './adding';
import s from './Canvas.module.css';

const outputsOf = (d: NodeDef) => (Array.isArray(d.output) ? d.output : []).map(String);


function score(d: NodeDef, words: string[]): number {
  const name = d.name.toLowerCase(), disp = (d.display_name ?? '').toLowerCase(), all = `${name} ${disp} ${(d.category ?? '').toLowerCase()}`;
  if (!words.every(w => all.includes(w))) return -1;
  const q = words.join(' ');
  return (disp === q || name === q ? 100 : 0) + (disp.startsWith(q) || name.startsWith(q) ? 50 : 0) - disp.length / 100;
}

/** The search for a node to add. Closed, it is nothing: the list of every node is read and sorted only while it is
 * open (it used to be sorted again at every keystroke anywhere on the canvas). */
export function NodeSearch() {
  const open = useCanvas(c => !!c.search);
  return open ? <Search /> : null;
}

function Search() {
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
    const words = q.toLowerCase().split(/\s+/).filter(Boolean), from = at?.from, to = at?.to;
    return defs.filter(d => d.name === 'Reroute' || (!from || inputSpecs(d).some(([, sp]) => fits(specType(sp), from.type)))
      && (!to || outputsOf(d).some(o => fits(o, to.type))))
      .map(d => [d, score(d, words)] as const).filter(([, sc]) => sc >= 0)
      .sort((a, b) => b[1] - a[1] || (a[0].display_name ?? a[0].name).localeCompare(b[0].display_name ?? b[0].name))
      .slice(0, 60).map(([d]) => d);
  }, [defs, q, at]);
  const close = () => { canvas().set({ search: null }); setQ(''); setI(0); };

  const pick = (d: NodeDef) => {
    if (!at || !data) return;
    addNode(d, at, data.widgets as Record<string, CanvasWidget[]>);
    close();
  };

  return <Dialog opened={!!at} onClose={close} title={at?.from ? `Add a node for ${at.from.type}` : at?.to ? `Add a node giving ${at.to.type}` : 'Add a node'} size={520}>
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
