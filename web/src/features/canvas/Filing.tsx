// A node that saves files (it has a filename prefix): ComfyShelf files what a job makes, so the prefix is not
// shown. The node says which collection and tags its images get instead, both optional, kept among the node's
// properties in the workflow file (app/canvas.py: output_labels).
import { useLabels } from '../../api/queries';
import { Suggest, TagsField } from '../../ui';
import { setNode, type WfNode } from './doc';
import { edit } from './store';
import s from './Canvas.module.css';

export const FILE_PREFIX = 'filename_prefix', KEY = 'comfyshelf';
type Labels = { collection?: string; tags?: string[] };

export function Filing({ n }: { n: WfNode }) {
  const { data: known } = useLabels();
  const now = (n.properties?.[KEY] ?? {}) as Labels;
  const put = (patch: Labels) => edit(wf => {
    const next = { ...now, ...patch }, props = { ...n.properties };
    if (next.collection || next.tags?.length) props[KEY] = { ...(next.collection ? { collection: next.collection } : {}), ...(next.tags?.length ? { tags: next.tags } : {}) };
    else delete props[KEY];
    return setNode(wf, n.id, { properties: props });
  }, `file:${n.id}:${Object.keys(patch)[0]}`);
  return <>
    <div className={s.widget}><label>collection</label>
      <Suggest className="nodrag" size="xs" aria-label="collection" placeholder="none" value={now.collection ?? ''} onChange={v => put({ collection: v })}
        data={known?.collections.map(c => c.name).filter(c => c !== 'default') ?? []} /></div>
    <div className={s.widget}><label>tags</label>
      <TagsField className="nodrag" size="xs" aria-label="tags" placeholder={now.tags?.length ? '' : 'none'} value={now.tags ?? []} onChange={v => put({ tags: v })}
        data={known?.tags.map(t => t.name) ?? []} /></div>
  </>;
}
