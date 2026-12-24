// The video editor (editor/web, a module of its own) in a tab. This file is ComfyShelf's side of it: the editor's API
// through ComfyShelf's (/api/editor), the gallery to pick media from, ComfyShelf's colours, and the open project kept
// in the address (ui's edit), so Back and a link reach it.
import { type EditorHost, type EditorTheme, VideoEditor } from '@reel/editor';
import { useMemo } from 'react';
import { toast } from '../../ui';
import { ui, useUi } from '../../store/ui';
import { pickMedia } from './picking';
import { MediaPicker } from './MediaPicker';
import s from './Editor.module.css';

/** ComfyShelf's colours, as CSS variables: the editor follows light and dark with the rest of the page. */
const THEME: Partial<EditorTheme> = {
  background: 'var(--mantine-color-body)',
  surface: 'var(--mantine-color-default)',
  raised: 'var(--mantine-color-default-hover)',
  border: 'var(--mantine-color-default-border)',
  text: 'var(--mantine-color-text)',
  dim: 'var(--mantine-color-dimmed)',
  accent: 'var(--mantine-primary-color-filled)',
  accentText: 'var(--mantine-primary-color-contrast)',
  danger: 'var(--mantine-color-red-filled)',
  font: 'var(--mantine-font-family)',
  radius: 'var(--mantine-radius-sm)',
};

export default function EditorPage() {
  const project = useUi(x => x.edit) || null;
  const host = useMemo<EditorHost>(() => ({
    api: '/api/editor',
    pickMedia,
    picks: ['video', 'picture'],
    onExported: () => toast('The video was exported. It is in the gallery.'),
    onFrameSaved: () => toast('The frame was saved. It is in the gallery.'),
  }), []);
  return <div className={s.page}>
    <VideoEditor host={host} project={project} onProject={id => ui().set({ edit: id ?? '' })} theme={THEME} />
    <MediaPicker />
  </div>;
}
