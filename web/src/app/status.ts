// The status bar along the bottom: each feature with something to say there has a status.tsx exporting `status`
// (StatusDefs), found here by file name, or from an extension's `status`. A new item is one new file; nothing else changes.
import type { ComponentType } from 'react';
import { byOrder, point } from '../lib/points';

export interface StatusDef {
  id: string;
  /** Left to right within its side, smallest first. */
  order: number;
  /** start: what is happening (jobs, downloads); end: the machine (load, disks) and the logs. */
  side: 'start' | 'end';
  View: ComponentType;
  /** On a phone: on its single line (and its status page), a button beside that line (button), on the status page only (the default), or not at all. */
  phone?: 'line' | 'button' | 'page' | 'off';
}

const found = import.meta.glob<{ status: StatusDef[] }>('../features/*/status.tsx', { eager: true });

export const statusItems = point<StatusDef>('status', Object.values(found).flatMap(m => m.status), byOrder);
