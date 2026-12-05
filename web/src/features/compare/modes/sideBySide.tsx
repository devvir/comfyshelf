import type { CompareMode } from '../modes';
import { Img, Pane } from '../Pane';
import s from '../Compare.module.css';

export const mode: CompareMode = {
  id: 'side', label: 'Side by side', order: 10,
  View: ({ a, b, src, view }) => <div className={s.split}>
    <Pane view={view} label="A"><Img src={src(a)} alt="A" /></Pane>
    <Pane view={view} label="B"><Img src={src(b)} alt="B" /></Pane>
  </div>,
};
