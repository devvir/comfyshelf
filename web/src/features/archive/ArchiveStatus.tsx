// The model archive's state at the top of Tools > Models: the folder being set (or why it could not be), what the
// archive holds, reachable or not, the move under way, moves waiting or failed, and a warning when the models marked
// Always keep alone are over the size limit.
import { useArchive } from '../../api/queries';
import { baseName, bytes, plural } from '../../lib/format';
import { Button, Group, Notice, ProgressBar, Text } from '../../ui';
import { dismissMoves } from './actions';

const DOING: Record<string, string> = { archive: 'Archiving', restore: 'Restoring', copy: 'Copying to the archive', check: 'Checking' };

export function ArchiveStatus() {
  const { data: a } = useArchive();
  if (!a || (!a.configured && !a.setting)) return null;
  const failed = a.moves.filter(m => m.error), waiting = a.moves.filter(m => !m.error).length, p = a.progress, set = a.setting;
  const held = a.archived.reduce((n, m) => n + m.size, 0), broken = a.archived.filter(m => m.complete === false);
  return <>
    {set && (set.error
      ? <Notice tone="warn" title="⚠ The archive folder could not be set">{set.error}</Notice>
      : <div data-archive-setting>
        <Text size="sm">{set.folder ? `Setting the archive folder to ${set.folder}.` : 'Turning the model archive off.'}</Text>
        <ProgressBar value={100} animated />
      </div>)}
    {a.configured && a.reachable && <Text size="sm" data-archive-summary>{`Model archive: ${a.folder} · ${plural(a.archived.length, 'model')}, ${bytes(held)}`}</Text>}
    {!a.reachable && <Notice tone="warn" title="⚠ The model archive cannot be reached">
      {`The archive folder ${a.folder} is not available. ${waiting ? `${plural(waiting, 'move')} will be done when it is.` : 'Models are moved when it is.'}`}</Notice>}
    {a.space.kept_over && <Notice tone="warn" title="⚠ The size limit cannot be met">
      {`The models marked Always keep take ${bytes(a.space.kept)}, more than the ${bytes(a.space.limit)} limit.`}</Notice>}
    {!!broken.length && <Notice tone="warn" title={`⚠ ${plural(broken.length, 'archived model')} incomplete`}>
      {`${broken.map(m => baseName(m.rel)).join(', ')}. ${broken.length === 1 ? 'This file is' : 'These files are'} shorter than ${broken.length === 1 ? 'its' : 'their'} own header says, so a copy was cut short. Copy ${broken.length === 1 ? 'it' : 'them'} into the archive again, or download ${broken.length === 1 ? 'it' : 'them'} again. An incomplete file is not restored.`}</Notice>}
    {p && <div data-archive-progress>
      <Text size="sm">{`${DOING[p.action] ?? p.action} ${baseName(p.rel)} · ${Math.floor(100 * p.done / Math.max(1, p.total))}%`}</Text>
      <ProgressBar value={100 * p.done / Math.max(1, p.total)} />
    </div>}
    {a.reachable && waiting > (p ? 1 : 0) && <Text size="sm" c="dimmed">{`${plural(waiting - (p ? 1 : 0), 'model')} waiting to be moved.`}</Text>}
    {failed.map(m => <Group key={m.rel} gap={8} mt={4}>
      <Text size="sm">⚠ {baseName(m.rel)}: {m.error}</Text>
      <Button size="xs" tone="ghost" onClick={() => dismissMoves([m.rel])}>Dismiss</Button>
    </Group>)}
  </>;
}
