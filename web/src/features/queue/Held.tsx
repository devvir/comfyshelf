// The queue starts no job for want of disk space (app/room.py): said in the Queue's bar, with the ways to make room.
import { isRoot } from '../../app/who';
import { session } from '../../store/session';
import { useUi } from '../../store/ui';
import { Button, showMenuAt, Tip } from '../../ui';

const ways = () => [
  { label: 'Models', run: () => useUi.getState().set({ tab: 'library', tool: 'models' }) },
  { label: 'Trash', run: () => { const u = useUi.getState(); u.set({ tab: 'gallery', f: {}, q: '', p: { ...u.p, trashed: '1', kept: '0', kind: 'all' } }); } },
  { label: 'Limit in Settings', run: () => session().set({ settings: true, settingsPage: 'ComfyUI' }) },
];

/** why: the server's sentence. */
export function Held({ why }: { why: string }) {
  return <>
    <Tip label={why}><span className="warn" data-held> · waiting for disk space</span></Tip>
    {isRoot() && <> <Button size="compact-xs" onClick={e => showMenuAt(e.currentTarget, ways())}>Free space...</Button></>}
  </>;
}
