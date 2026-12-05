// In the gallery's toolbar: the collection and tags filtering it, each with × to drop it; with two tags or more,
// whether images need all of them or any.
import { useUi } from '../../store/ui';
import { Segmented } from '../../ui';
import { dropCollection, dropTag } from './filters';
import s from './Labels.module.css';

export function ActiveLabels() {
  const f = useUi(u => u.f), mode = useUi(u => u.tagmode), set = useUi(u => u.set);
  const tags = f.tag ?? [], coll = f.coll?.[0];
  if (!tags.length && !coll) return null;
  return <span className={s.active}>
    {coll && <span className={s.pill} data-kind="coll">{coll}<button aria-label={`Not ${coll}`} onClick={dropCollection}>×</button></span>}
    {tags.map(t => <span key={t} className={s.pill}>{t}<button aria-label={`Not ${t}`} onClick={() => dropTag(t)}>×</button></span>)}
    {tags.length > 1 && <Segmented size="xs" data={[['all', 'All'], ['any', 'Any']]} value={mode} onChange={v => set({ tagmode: v })} aria-label="Tags" />}
  </span>;
}
