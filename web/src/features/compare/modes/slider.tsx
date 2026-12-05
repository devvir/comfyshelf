// Before and after: B under A, A cut at the handle (drag it; the rest of the image pans).
import type { CompareMode } from '../modes';
import { Img, Pane } from '../Pane';
import s from '../Compare.module.css';

export const mode: CompareMode = {
  id: 'slider', label: 'Slider', order: 20, opts: { at: 50 },
  View: ({ a, b, src, view, opts, setOpts }) => {
    const drag = (e: React.PointerEvent<HTMLElement>) => {
      const box = e.currentTarget.parentElement!.getBoundingClientRect();
      const move = (m: PointerEvent) => setOpts({ at: Math.min(100, Math.max(0, 100 * (m.clientX - box.left) / box.width)) });
      const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); };
      window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
      e.preventDefault();
    };
    return <div className={s.single}>
      <Pane view={view}><Img src={src(b)} alt="B" /></Pane>
      <div className={s.clip} style={{ clipPath: `inset(0 ${100 - opts.at}% 0 0)` }}><Pane view={view}><Img src={src(a)} alt="A" /></Pane></div>
      <div className={s.handle} data-handle style={{ left: `${opts.at}%` }} onPointerDown={drag} role="slider" aria-label="A and B"
        aria-valuenow={Math.round(opts.at)} aria-valuemin={0} aria-valuemax={100} tabIndex={0}
        onKeyDown={e => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') setOpts({ at: Math.min(100, Math.max(0, opts.at + (e.key === 'ArrowLeft' ? -5 : 5))) }); }} />
      <div className={s.cornerA}>A</div><div className={s.cornerB}>B</div>
    </div>;
  },
};
