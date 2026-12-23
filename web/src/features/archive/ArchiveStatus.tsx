// The model folders' state at the top of Tools > Models: a folder being set (or why it could not be), what the store
// (the archive or backup folder) holds, reachable or not, the move under way, moves waiting or failed, files that
// could not be read, and a warning when the models marked Always keep alone are over a main's max size.
import { useArchive } from '../../api/queries';
import { baseName, bytes, plural } from '../../lib/format';
import { useUi } from '../../store/ui';
import { ask, Button, Group, Notice, ProgressBar, Text } from '../../ui';
import { useExploreState } from '../explore/api';
import { deleteStored, dismissMoves, settleFile, tidyFolder } from './actions';

const ROLE: Record<string, string> = { main: 'Main', archive: 'Archive', backup: 'Backup' };

const SHOWN = 3;  // files a notice lists before "and N more"

/** Explore, searching for the model a file is (its name without the extension). */
function findOnline(rel: string) {
  const q = baseName(rel).replace(/\.[^.]+$/, '');
  const st = useExploreState.getState();
  st.set({ ask: { ...st.ask, q }, typed: q, open: null });
  useUi.getState().set({ tab: 'explore' });
}

async function removeBroken(rel: string, store: string) {
  if (!await ask({ title: `Delete ${baseName(rel)}?`, message: `The damaged copy of ${baseName(rel)} is deleted from the ${store} folder. A copy in a main model folder is not touched.`, action: 'Delete', danger: true })) return;
  await deleteStored([rel]);
}

async function moveIntoPlace(name: string, from: string, to: string) {
  if (!await ask({ title: `Move ${name} into place?`, message: `The files in ${from} are moved into ${to}. A file that ${to} already has with the same size is deleted from ${from}. A file that differs stays in ${from}, listed here with a choice.`, action: 'Move' })) return;
  await tidyFolder(name);
}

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
    {a.folders.filter(f => !f.kept_over && f.reading_use).map(f => <Notice key={f.slot} tone="info" title={`${Named(f.slot)} is over its max size`}>
      {`ComfyShelf is still reading from the images which models were used last. Models move out of ${named(f.slot)} once that is done.`}</Notice>)}
    {a.folders.filter(f => !f.kept_over && f.stays_over != null).map(f => <Notice key={f.slot} tone="warn" title={`⚠ ${Named(f.slot)} cannot get under its max size`}>
      {[`After the models that may move, ${named(f.slot)} still holds ${bytes(f.stays_over!)}, more than its ${bytes(f.limit)} max size.`,
        f.held_recent ? `${plural(f.held_recent, 'model')} ${f.held_recent === 1 ? 'was' : 'were'} used or added within the days set in Archive models unused for. Lower that setting to let ${f.held_recent === 1 ? 'it' : 'them'} move.` : '',
        f.held_kept ? `${plural(f.held_kept, 'model')} ${f.held_kept === 1 ? 'is' : 'are'} marked Always keep.` : '',
        f.held_queued ? `${plural(f.held_queued, 'model')} ${f.held_queued === 1 ? 'is' : 'are'} needed by jobs in the queue and will move after them.` : ''].filter(Boolean).join(' ')}</Notice>)}
    {broken.map(m => <Group key={m.rel} gap={8} mt={4} wrap="nowrap" data-broken>
      <Text size="sm">{`⚠ ${baseName(m.rel)} in the ${store} is shorter than its own header says.`}</Text>
      <Button size="xs" tone="ghost" onClick={() => findOnline(m.rel)}>Find in Explore</Button>
      <Button size="xs" tone="ghost" onClick={() => removeBroken(m.rel, store)}>Delete</Button>
    </Group>)}
    {a.misplaced.map(m => m.count > m.differ.length && <Group key={m.name} gap={8} mt={4} wrap="nowrap" data-misplaced>
      <Text size="sm">{m.nested
        ? `⚠ ${m.folder} holds ${plural(m.count - m.differ.length, 'model file')} in a models folder copied into the ${store}. ComfyUI does not look there.`
        : `⚠ ${m.folder} holds ${plural(m.count, 'model file')} outside any model folder. ComfyUI does not look there.`}</Text>
      {m.nested && <Button size="xs" tone="ghost" loading={m.moving} onClick={() => moveIntoPlace(m.name, m.folder, a.folder)}>Move into place</Button>}
    </Group>)}
    {a.misplaced.flatMap(m => m.differ.map(rel => <Group key={`${m.name}/${rel}`} gap={8} mt={4} wrap="nowrap" data-differ>
      <Text size="sm">{`⚠ ${m.folder}/${rel} differs from ${a.folder}/${rel}.`}</Text>
      <Button size="xs" tone="ghost" onClick={() => settleFile(m.name, rel, 'store')}>{`Keep the ${store}'s`}</Button>
      <Button size="xs" tone="ghost" onClick={() => settleFile(m.name, rel, 'this')}>Use this copy</Button>
    </Group>))}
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
