// Esc in the side panel: leaves the full screen (to the panel, or to the gallery it was opened from), then closes the panel. Its other keys are commands (commands.ts).
import type { KeysDef } from '../../app/keys';
import { session } from '../../store/session';
import { closeDetail, leaveFull } from '../gallery/actions';

export const keys: KeysDef = {
  order: 20,
  onKey(e) {
    const s = session();
    if (e.key !== 'Escape') return false;
    if (s.full) { leaveFull(); return true; }
    if (s.detail) { closeDetail(); return true; }
    return false;
  },
};
