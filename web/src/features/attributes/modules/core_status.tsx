// Which images the gallery shows: with metadata, without, all, or the trash (with how many, and emptying it).
import { setParam, useParam } from '../../../store/ui';
import { destroyImages } from '../../gallery/actions';
import s from '../../gallery/Sidebar.module.css';
import type { FilterProps, ModuleUI } from '../ui';

function Images({ a, F }: FilterProps) {
  const meta = useParam('meta', String(a.options.default ?? ''));
  const choices = Object.entries((a.options.choices ?? {}) as Record<string, string>);
  return <>
    <h3 className={s.h}>{a.label}</h3>
    <div className={s.chips}>
      {choices.map(([v, l]) => <button key={v} className={s.metaChip} data-on={meta === v || undefined} onClick={() => setParam('meta', v)}>
        {l}{v === 'trash' && F.counts.trash ? ` ${F.counts.trash}` : ''}</button>)}
    </div>
    {meta === 'trash'
      ? <p className={`${s.note} muted`}>{F.counts.trash || 0} in the trash{F.counts.trash ? <> · <button className={s.clear} onClick={() => destroyImages([], true)}>Empty trash</button></> : null}</p>
      : <p className={`${s.note} muted`}>{F.counts.total || 0} images, {F.counts.with_meta || 0} with metadata{F.counts.missing ? `, ${F.counts.missing} missing` : ''}</p>}
  </>;
}

export const ui: ModuleUI = { module: 'core_status', filters: { meta: Images } };
