// What differs: |A − B| per pixel (black: the same), brightened by the gain to show small differences.
import type { CompareMode } from '../modes';
import { Img, Pane } from '../Pane';
import { Hint, Slider } from '../../../ui';
import s from '../Compare.module.css';

export const mode: CompareMode = {
  id: 'diff', label: 'Difference', order: 30, opts: { gain: 3 },
  View: ({ a, b, src, view, opts }) => <div className={s.single} style={{ filter: `brightness(${opts.gain})` }}>
    <Pane view={view} className={s.isolate}>
      <Img src={src(b)} alt="B" />
      <Img src={src(a)} alt="A − B" style={{ mixBlendMode: 'difference' }} />
    </Pane>
  </div>,
  Controls: ({ opts, setOpts }) => <span className={s.gain}><Hint>Gain</Hint>
    <Slider w={140} min={1} max={16} step={0.5} value={opts.gain} onChange={v => setOpts({ gain: v })} aria-label="Gain" />
    <Hint>{opts.gain}×</Hint></span>,
};
