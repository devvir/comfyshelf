// The live preview's anchor in the status bar (not on a phone, where it is a pill above the tabs): it never moves,
// so showing and hiding the preview is one click in the same place, whatever the preview's size.
import type { StatusDef } from '../../app/status';
import { closePreview, openPreview, usePreviewOpen } from '../../store/session';
import s from '../shell/StatusBar.module.css';
import { usePreviewDoing } from './doing';

function PreviewAnchor() {
  const open = usePreviewOpen(), { doing } = usePreviewDoing();
  return <button type="button" className={`${s.item} ${s.link}`} aria-pressed={open} data-preview-anchor
    title={open ? 'Hide the live preview' : 'Show the live preview'} onClick={open ? closePreview : openPreview}>
    {open ? '▾' : '▴'} Preview{doing && <span className={s.dim}>· {doing}</span>}
  </button>;
}

export const status: StatusDef[] = [{ id: 'preview', order: 40, side: 'end', View: PreviewAnchor, phone: 'off' }];
