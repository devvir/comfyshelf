// Stars in the sidebar: whose to count (all: yours, else predicted; mine; auto), and how far the scorer is.
import { setParam, useParam } from '../../../store/ui';
import { count } from '../../../lib/format';
import { Segmented, Tip } from '../../../ui';
import s from '../Filters.module.css';
import { Chips } from '../types/choice';
import type { FilterProps, ModuleUI } from '../ui';

function Stars(p: FilterProps) {
  const by = useParam('starsby'), sc = p.F.scores;
  return <>
    <Chips {...p} head={<Segmented size="xs" value={by} onChange={v => setParam('starsby', v)} data={[['', 'all'], ['me', 'mine'], ['auto', 'auto']]} className={s.seg} />} />
    {sc && (sc.status || sc.done < sc.of) &&
      <Tip label={sc.status || 'Automatic scores'}><small className={`${s.note} muted`}>{sc.status.startsWith('error') ? 'Scoring failed' : sc.status ? 'Scorer loading…' : `Scored ${count(sc.done)}/${count(sc.of)}`}</small></Tip>}
  </>;
}

export const ui: ModuleUI = { module: 'core_stars', filters: { stars: Stars } };
