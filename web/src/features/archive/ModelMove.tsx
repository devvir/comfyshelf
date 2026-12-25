// A model's own store controls, in its row of Library > Models: Always keep, and moving it to the archive or backup
// folder, or back. A model with a move asked for shows that move instead, until it is done (the moves list is the
// one source).
import { useArchive } from '../../api/queries';
import { Button, Group, IconButton } from '../../ui';
import { baseName } from '../../lib/format';
import { keepModels, moveModels } from './actions';

const DOING: Record<string, string> = { archive: 'Moving', restore: 'Restoring', copy: 'Copying' };

export function ModelMove({ rel, file, kept, onDisk = true }: { rel: string | null | undefined; file: string; kept: boolean; onDisk?: boolean }) {
  const { data: a } = useArchive();
  if (!a?.configured || !rel) return null;
  const move = a.moves.find(m => m.rel === rel && !m.error);
  const p = a.progress?.rel === rel ? a.progress : null;
  return <Group gap={4} wrap="nowrap">
    <IconButton icon={kept ? 'pinned' : 'pin'} iconSize={16} size="sm" label={kept ? 'Always kept' : 'Always keep'}
      onClick={() => keepModels([baseName(file)], !kept)} />
    {move && move.action !== 'copy'
      ? <Button size="xs" disabled>{`${DOING[move.action]}${p ? ` ${Math.floor(100 * p.done / Math.max(1, p.total))}%` : '…'}`}</Button>
      : onDisk
        ? <Button size="xs" onClick={() => moveModels([rel], 'archive')}>{a.role === 'backup' ? 'To backup' : 'Archive'}</Button>
        : <Button size="xs" tone="primary" onClick={() => moveModels([rel], 'restore')}>Restore</Button>}
  </Group>;
}
