// In the gallery's toolbar: the collection and tags filtering it, each with × to drop it; with two tags or more,
// whether images need all of them or any.
import { setParam, useUi } from '../../store/ui';
import { known } from '../attributes/api';
import { Segmented } from '../../ui';
import { dropCollection, dropTag } from './filters';
import s from './Labels.module.css';

export function ActiveLabels() {
  const f = useUi(u => u.f), picked = useUi(u => u.p.tagmode);
  // unless chosen: as the attribute says (the server's default, not a second one kept here)
  const mode = picked ?? known().find(a => a.id === 'tags')?.params.find(x => x.name === 'tagmode')?.default ?? 'any';
  const tags = f.tag ?? [], coll = f.coll?.[0];
  if (!tags.length && !coll) return null;
  return <span className={s.active}>
    {coll && <span className={s.pill} data-kind="coll">{coll}<button aria-label={`Not ${coll}`} onClick={dropCollection}>×</button></span>}
    {tags.map(t => <span key={t} className={s.pill}>{t}<button aria-label={`Not ${t}`} onClick={() => dropTag(t)}>×</button></span>)}
    {tags.length > 1 && <Segmented size="xs" data={[['any', 'Any'], ['all', 'All']]} value={mode} onChange={v => setParam('tagmode', v)} aria-label="Tags" />}
  </span>;
}
