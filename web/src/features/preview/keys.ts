// Esc in the live preview, while it is the active thing (just opened, or clicked, until another key or click):
// minimises it. Its other keys are commands (commands.ts).
import type { KeysDef } from '../../app/keys';
import { closePreview, previewActive, previewOpen, session } from '../../store/session';

export const keys: KeysDef = {
  order: 10,
  onKey(e) {
    if (!previewOpen() || !session().preview.active) return false;
    if (e.key === 'Escape') { e.preventDefault(); closePreview(); return true; }
    if (!['Shift', 'Control', 'Alt', 'Meta'].includes(e.key)) previewActive(false);  // another key: the page's again
    return false;
  },
};
