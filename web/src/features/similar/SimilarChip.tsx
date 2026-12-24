// In the gallery's toolbar while "Similar" is open: the image the others are like, the measure, how close counts
// (a slider, starting at the setting), and × to go back to the gallery (the browser's Back does too).
import { useEffect, useState } from 'react';
import { Dropdown, Slider, Tip } from '../../ui';
import { useBackCloses } from '../../lib/back';
import { closeSimilar, setCut, setMeasure, useMeasures, useSimilar } from './similar';
import { galleryItems } from '../gallery/useGallery';
import { noun } from '../../lib/format';
import s from './Similar.module.css';

export function SimilarChip() {
  const now = useSimilar(), measures = useMeasures().data;
  const m = measures?.find(x => x.id === now?.by);
  const cut = now?.cut ?? m?.cut ?? 0;
  const [at, setAt] = useState(cut);  // while the slider is dragged; the gallery follows when it is let go
  useEffect(() => setAt(cut), [cut]);
  useBackCloses(!!now, closeSimilar);
  if (!now) return null;
  return <span className={s.chip} role="group" aria-label="Similar">
    <Tip label={`Similar to this ${noun(galleryItems().filter(c => c.id === now.id))}`}><img className={s.of} src={`/thumb/${now.id}`} alt="" /></Tip>
    <span className={s.what}>Similar</span>
    <Dropdown size="xs" w={132} aria-label="Measure" value={now.by} onChange={v => v && setMeasure(v)}
      data={(measures ?? []).map(x => ({ value: x.id, label: x.label, disabled: !x.ready }))} />
    <Slider className={s.cut} aria-label="How close" min={0} max={100} step={1} value={at} onChange={setAt} onChangeEnd={setCut} />
    <span className={s.n}>{at}</span>
    {m && m.ready < m.of && <Tip label={`${m.ready} of ${m.of} files compared`}><span className={s.part}>{Math.floor(100 * m.ready / Math.max(1, m.of))}%</span></Tip>}
    <Tip label="Back to the gallery"><button className={s.x} aria-label="Close Similar" onClick={closeSimilar}>×</button></Tip>
  </span>;
}
