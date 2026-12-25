// The live preview's anchor in the status bar (not on a phone, where it is a pill above the tabs): it never moves,
// so showing and hiding the preview is one click in the same place, whatever the preview's size. What the engine is
// doing comes before the word, so the word stays where it is as that text changes.
import type { StatusDef } from '../../app/status';
import { closePreview, openPreview, usePreviewOpen } from '../../store/session';
import s from '../shell/StatusBar.module.css';
import { usePreviewDoing } from './doing';

function PreviewAnchor() {
  const open = usePreviewOpen(), { doing } = usePreviewDoing();
  return <button type="button" className={`${s.item} ${s.link}`} aria-pressed={open} data-preview-anchor
    title={open ? 'Hide the live preview' : 'Show the live preview'} onClick={open ? closePreview : openPreview}>
    {doing && <span className={s.dim}>{doing} ·</span>}<span className={s.caret} data-open={open || undefined}>▴</span> Preview
  </button>;
}

export const status: StatusDef[] = [{ id: 'preview', order: 40, side: 'end', View: PreviewAnchor, phone: 'off' }];
