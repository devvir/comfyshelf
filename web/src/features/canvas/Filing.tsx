// A node that saves files (it has a filename prefix): ComfyShelf files what a job makes, so the prefix is not
// shown. The node says what its images get instead: the attributes given at creation (collection, tags...), all
// optional, kept among the node's properties in the workflow file (app/canvas.py: output_labels).
import { CreateWidgets, type Values } from '../attributes/Create';
import { setNode, type WfNode } from './doc';
import { edit } from './store';
import s from './Canvas.module.css';

export const FILE_PREFIX = 'filename_prefix', KEY = 'comfyshelf';
const given = (v: unknown) => !(v == null || v === '' || (Array.isArray(v) && !v.length));

export function Filing({ n }: { n: WfNode }) {
  const now = (n.properties?.[KEY] ?? {}) as Values;
  const put = (next: Values, changed: string) => edit(wf => {
    const kept = Object.fromEntries(Object.entries(next).filter(([, v]) => given(v))), props = { ...n.properties };
    if (Object.keys(kept).length) props[KEY] = kept; else delete props[KEY];
    return setNode(wf, n.id, { properties: props });
  }, `file:${n.id}:${changed}`);
  return <CreateWidgets values={now} onChange={put} row={s.widget} />;
}
