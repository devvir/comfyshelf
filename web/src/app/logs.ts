// The logs, opened from the status bar into the panel along the bottom: each feature with a log has a log.tsx
// exporting `logs` (LogDefs), found here by file name. A new log is one new file; nothing else changes.
import type { ComponentType } from 'react';
import { byOrder, point } from '../lib/points';
import { useSession } from '../store/session';

export interface LogDef {
  id: string;
  /** Its page's name, and its button's in the status bar ("Library log"). */
  label: string;
  order: number;
  View: ComponentType;
  /** Only root sees it (what the engine says is the machine's, not a space's). */
  root?: boolean;
}

const found = import.meta.glob<{ logs: LogDef[] }>('../features/*/log.tsx', { eager: true });

export const logs = point<LogDef>('logs', Object.values(found).flatMap(m => m.logs), byOrder);

/** Opens the panel on this log (or closes it, when it is already open there). engine: one engine's log. */
export function openLog(id: string, engine = ''): void {
  const { log, set } = useSession.getState();
  set(log === id && !engine ? { log: '' } : { log: id, logEngine: engine });
}
