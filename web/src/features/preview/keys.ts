// The live preview's keys, while it is the active thing (just opened, or clicked, until another key or click):
// Esc minimises it, Enter shows its job in the side panel, Space opens a new task from it.
import type { KeysDef } from '../../app/keys';
import { plain } from '../../app/keys';
import { closePreview, previewActive, previewOpen, session } from '../../store/session';
import { newTaskFromRunning, showRunning } from './comfy';

export const keys: KeysDef = {
  order: 10,
  onKey(e) {
    const s = session();
    if (!previewOpen() || !s.preview.active) return false;
    if (e.key === 'Escape') { e.preventDefault(); closePreview(); return true; }
    if (e.key === 'Enter' && plain(e)) { e.preventDefault(); showRunning(); return true; }
    if (e.key === ' ' && plain(e)) { e.preventDefault(); newTaskFromRunning(); return true; }
    if (!['Shift', 'Control', 'Alt', 'Meta'].includes(e.key)) previewActive(false);  // another key: the page's again
    return false;
  },
};
