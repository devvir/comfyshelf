// Esc in the Queue: clears the selection. Its other keys are commands (commands.ts).
import type { KeysDef } from '../../app/keys';
import { ui } from '../../store/ui';
import { queueKeys } from './QueueView';

export const keys: KeysDef = {
  order: 30,
  onKey(e) {
    if (e.key !== 'Escape' || ui().tab !== 'queue' || !queueKeys.some()) return false;
    queueKeys.clear();
    return true;
  },
};
