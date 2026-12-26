// What a job asks of the machine, in the line beside a window's Queue button, when that is worth knowing first
// (app/forecast.py). When a version of its model that takes less is here, a button puts it in the window.
import type { components } from '../../api/schema';
import { baseName } from '../../lib/format';
import { Button } from '../../ui';
import s from './MemoryNote.module.css';

type Note = components['schemas']['MemoryNote'];

/** onUse: puts these versions in the window in place of the files they are named for (none: the window has no field for
 *  them). can: whether the window's fields can take this swap. */
export function MemoryNote({ note, can, onUse }: { note: Note; can?: (file: string, use: string) => boolean; onUse?: (use: Record<string, string>) => void }) {
  const use = Object.fromEntries(Object.entries(note.use ?? {}).filter(([f, u]) => onUse && (!can || can(f, u))));
  const files = Object.values(use).map(baseName);
  return <span className={s.note} data-memory>
    <small className={`${note.short === false ? 'muted' : 'warn'} ${s.text}`} title={note.text}>{note.text}</small>
    {files.length > 0 && <Button size="compact-xs" title={`Use ${files.join(' and ')}`} onClick={() => onUse!(use)}>Use the lighter file{files.length > 1 ? 's' : ''}</Button>}
  </span>;
}
