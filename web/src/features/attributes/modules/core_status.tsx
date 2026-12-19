// Which images the gallery shows. Three switches, each adding its own: Kept (images in the library, not in the
// trash), Queued (the jobs waiting for theirs) and Trashed (the trash). The trash alone is Trashed alone. Then with
// metadata, without, or all. Above them, the kind of file: images, videos, or all.
import { setParam, useParam } from '../../../store/ui';
import { count, exact } from '../../../lib/format';
import { destroyImages } from '../../../app/destroy';
import s from '../Filters.module.css';
import type { FilterProps, ModuleUI } from '../ui';

function Images({ a, F }: FilterProps) {
  const meta = useParam('meta', String(a.options.default ?? ''));
  const kept = useParam('kept', '1') !== '0', queued = useParam('queued', '') === '1', trashed = useParam('trashed', '') === '1';
  const choices = Object.entries((a.options.choices ?? {}) as Record<string, string>);
  const sw = (name: string, on: boolean, label: string, n?: number, off = '') => <button className={s.metaChip} data-on={on || undefined} aria-pressed={on}
    title={exact(n)} onClick={() => setParam(name, on ? off : '1')}>{label}{n ? ` ${count(n)}` : ''}</button>;
  return <>
    <h3 className={s.h}>{a.label}</h3>
    <div className={s.chips}>
      {sw('kept', kept, 'Kept', F.counts.total, '0')}
      {sw('queued', queued, 'Queued', F.counts.queued)}
      {sw('trashed', trashed, 'Trashed', F.counts.trash)}
    </div>
    <div className={`${s.chips} ${s.states}`}>
      {choices.map(([v, l]) => <button key={v} className={s.metaChip} data-on={meta === v || undefined} onClick={() => setParam('meta', v)}>{l}</button>)}
    </div>
    <p className={`${s.note} muted`}>{count(F.counts.with_meta || 0)} of {count(F.counts.total || 0)} with metadata{F.counts.missing ? `, ${count(F.counts.missing)} missing` : ''}
      {trashed && F.counts.trash ? <> · <button className={s.clear} onClick={() => destroyImages([], true)}>Empty trash</button></> : null}</p>
  </>;
}

/** One kind of file at a time: images, videos, or all of them. */
function Kind({ a }: FilterProps) {
  const kind = useParam('kind', String(a.options.default ?? 'images'));
  const choices = Object.entries((a.options.choices ?? {}) as Record<string, string>);
  return <>
    <h3 className={s.h}>{a.label}</h3>
    <div className={s.chips}>
      {choices.map(([v, l]) => <button key={v} className={s.metaChip} data-on={kind === v || undefined} aria-pressed={kind === v} onClick={() => setParam('kind', v)}>{l}</button>)}
    </div>
  </>;
}

export const ui: ModuleUI = { module: 'core_status', filters: { meta: Images, kind: Kind } };
