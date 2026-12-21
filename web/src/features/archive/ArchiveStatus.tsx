// The model folders' state at the top of Tools > Models: a folder being set (or why it could not be), what the store
// (the archive or backup folder) holds, reachable or not, the move under way, moves waiting or failed, files that
// could not be read, and a warning when the models marked Always keep alone are over a main's max size.
import { useArchive } from '../../api/queries';
import { baseName, bytes, plural } from '../../lib/format';
import { Button, Group, Notice, ProgressBar, Text } from '../../ui';
import { dismissMoves } from './actions';

const ROLE: Record<string, string> = { main: 'Main', archive: 'Archive', backup: 'Backup' };

const SHOWN = 3;  // names a notice lists before "and N more"

/** A few names, then how many more: a notice stays a few lines long. */
const few = (names: string[]) => names.length > SHOWN ? `${names.slice(0, SHOWN).join(', ')} and ${names.length - SHOWN} more` : names.join(', ');

/** A folder named in a sentence: "the built-in folder", "folder 2". */
const named = (slot: number) => slot === 1 ? 'the built-in folder' : `folder ${slot}`;
const Named = (slot: number) => slot === 1 ? 'The built-in folder' : `Folder ${slot}`;

function doing(action: string, store: string): string {
  return { archive: `Moving to the ${store}`, restore: 'Bringing back', copy: `Copying to the ${store}`, check: 'Checking' }[action] ?? action;
}

export function ArchiveStatus() {
  const { data: a } = useArchive();
  if (!a) return null;
  const failed = a.moves.filter(m => m.error), waiting = a.moves.filter(m => !m.error).length, p = a.progress, set = a.setting;
  const held = a.archived.reduce((n, m) => n + m.size, 0), broken = a.archived.filter(m => m.complete === false);
  const store = a.role ?? 'archive', Store = ROLE[store] ?? store;
  return <>
    {set && (set.error
      ? <Notice tone="warn" title={`⚠ Folder ${set.slot} could not be set`}>{set.error}</Notice>
      : <div data-archive-setting>
        <Text size="sm">{set.folder ? `Setting folder ${set.slot} to ${set.folder} (${ROLE[set.role] ?? set.role}).` : `Turning folder ${set.slot} off.`}</Text>
        <ProgressBar value={100} animated />
      </div>)}
    {a.configured && a.reachable && <Text size="sm" data-archive-summary>{`${Store}: ${a.folder} · ${plural(a.archived.length, 'model')}, ${bytes(held)}`}</Text>}
    {a.configured && !a.reachable && <Notice tone="warn" title={`⚠ The ${store} folder cannot be reached`}>
      {`The ${store} folder ${a.folder} is not available. ${waiting ? `${plural(waiting, 'move')} will be done when it is.` : 'Models are moved when it is.'}`}</Notice>}
    {a.folders.filter(f => f.slot !== 1 && f.role === 'main' && !f.reachable).map(f =>
      <Notice key={f.slot} tone="warn" title={`⚠ ${Named(f.slot)} cannot be reached`}>{`The folder ${f.folder} is not available. Its models cannot be loaded until it is.`}</Notice>)}
    {a.folders.filter(f => f.kept_over).map(f => <Notice key={f.slot} tone="warn" title={`⚠ ${Named(f.slot)} cannot stay under its max size`}>
      {`The models marked Always keep take ${bytes(f.kept)} in ${named(f.slot)}, more than its ${bytes(f.limit)} max size.`}</Notice>)}
    {!!broken.length && <Notice tone="warn" title={`⚠ ${plural(broken.length, 'model')} in the ${store} incomplete`}>
      {`${few(broken.map(m => baseName(m.rel)))}. ${broken.length === 1 ? 'This file is' : 'These files are'} shorter than ${broken.length === 1 ? 'its' : 'their'} own header says, so a copy was cut short. An incomplete file is never brought back.`}</Notice>}
    {a.misplaced.map(m => <Notice key={m.folder} tone="warn" title={`⚠ ${plural(m.count, 'model file')} in ${m.folder} not used`}>
      {`ComfyUI does not look in ${m.folder}. Move the files up into ${a.folder}, beside loras and checkpoints. The ${store} does not count them until then.`}</Notice>)}
    {!!a.unreadable.length && <Notice tone="warn" title={`⚠ ${plural(a.unreadable.length, 'file')} in the ${store} cannot be read`}>
      {a.unreadable.slice(0, SHOWN).map(u => <div key={u.rel}>{u.error}</div>)}
      {a.unreadable.length > SHOWN && <div>{`And ${a.unreadable.length - SHOWN} more.`}</div>}</Notice>}
    {p && <div data-archive-progress>
      <Text size="sm">{`${doing(p.action, store)} ${baseName(p.rel)} · ${Math.floor(100 * p.done / Math.max(1, p.total))}%`}</Text>
      <ProgressBar value={100 * p.done / Math.max(1, p.total)} />
    </div>}
    {a.reachable && waiting > (p ? 1 : 0) && <Text size="sm" c="dimmed">{`${plural(waiting - (p ? 1 : 0), 'model')} waiting to be moved.`}</Text>}
    {failed.map(m => <Group key={m.rel} gap={8} mt={4}>
      <Text size="sm">⚠ {baseName(m.rel)}: {m.error}</Text>
      <Button size="xs" tone="ghost" onClick={() => dismissMoves([m.rel])}>Dismiss</Button>
    </Group>)}
  </>;
}
