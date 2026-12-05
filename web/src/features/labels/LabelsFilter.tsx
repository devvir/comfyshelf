// In the gallery's sidebar: collections (where images live) and tags (what they are), each with how many images;
// the tags last used first, any other found by typing.
import { useState } from 'react';
import { useLabels } from '../../api/queries';
import { useUi } from '../../store/ui';
import { Suggest } from '../../ui';
import { addTag, pickCollection, toggleTag } from './filters';
import s from './Labels.module.css';

const SHOWN = 14;

export function LabelsFilter() {
  const { data } = useLabels();
  const f = useUi(u => u.f);
  const [q, setQ] = useState('');
  if (!data) return null;
  const tags = new Set((f.tag ?? []).map(t => t.toLowerCase())), coll = f.coll?.[0];
  return <>
    <h3 className={s.h}>Collections</h3>
    <div className={s.list}>{data.collections.map(c => <button key={c.name} className={s.item} data-on={coll === c.name || undefined}
      onClick={() => pickCollection(c.name)}>
      <span>{c.name}</span><span className={s.n}>{c.n}</span>
    </button>)}</div>
    <h3 className={s.h}>Tags</h3>
    <div className={s.chips}>{data.tags.slice(0, SHOWN).map(t => <button key={t.name} className={s.chip} data-on={tags.has(t.name.toLowerCase()) || undefined}
      onClick={() => toggleTag(t.name)}>{t.name} <span className={s.n}>{t.n}</span></button>)}</div>
    {data.tags.length > SHOWN && <Suggest size="xs" placeholder="Find a tag" value={q} onChange={setQ} data={data.tags.map(t => t.name)}
      onOptionSubmit={v => { addTag(v); setQ(''); }} onCommit={v => { if (data.tags.some(t => t.name === v)) { addTag(v); setQ(''); } }} aria-label="Find a tag" />}
  </>;
}
