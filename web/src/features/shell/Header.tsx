// The top bar: the tabs, the video editor's icon, and the avatar with the menu (Tools, Library, Settings, a scan of
// the file system...). What is happening is in the status bar along the bottom.
import { BAR_TABS, TOOL_TABS } from '../../app/tabs';
import { useAccess, useRoot } from '../../app/who';
import { useUi } from '../../store/ui';
import { IconButton, showMenuAt, type MenuEntry } from '../../ui';
import { switchProfile } from '../access/AccessGate';
import { NewTaskButton } from '../create/NewTaskButton';
import { Avatar } from './Avatar';
import s from './Header.module.css';


/** The space you are in, and a menu to switch to another: shown only to someone with several. Root also sees the
 * other users' own spaces, under View as: their images and videos are looked at and deleted there, nothing else. */
function Space() {
  const { data } = useAccess(), root = useRoot();
  if (!data?.user || data.profiles.length < 2) return null;
  const me = data.user.name, theirs = (p: { own: boolean; owner: string | null }) => p.own && !!p.owner && p.owner !== me;
  const entry = (p: (typeof data.profiles)[number]): MenuEntry => ({ label: theirs(p) ? `${p.owner}'s space` : p.name, on: p.id === data.profile?.id, run: () => void switchProfile(p.id) });
  const others = root ? data.profiles.filter(theirs) : [];
  const entries: MenuEntry[] = [{ h: 'Space' }, ...data.profiles.filter(p => !theirs(p)).map(entry),
    ...(others.length ? ['-' as const, { h: 'View as' } as MenuEntry, ...others.map(entry)] : [])];
  const viewing = !!data.profile && !data.can_add;
  return <button type="button" className={s.space} aria-label="Switch space" title="Switch space" onClick={e => showMenuAt(e.currentTarget, entries)}>
    <span className={viewing ? s.in : s.who}>{data.profile?.name}{viewing ? ' (view and delete)' : ''}</span> ▾
  </button>;
}


export function Header() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set);
  return (
    <header className={s.header}>
      <h1 className={s.brand}>ComfyShelf</h1>
      <NewTaskButton />
      <nav className={s.tabs} role="tablist">
        {BAR_TABS.map(({ id, label, Badge }) => <button key={id} role="tab" data-tab={id} className={s.tab} aria-selected={tab === id} onClick={() => set({ tab: id })}>
          {label}{Badge && <Badge />}
        </button>)}
      </nav>
      <span className={s.spacer} />
      <Space />
      <span className={s.tools}>
        {TOOL_TABS.map(t => <IconButton key={t.id} icon={t.icon} iconSize={20} size={36} label={t.label} data-tab={t.id}
          aria-pressed={tab === t.id} onClick={() => set({ tab: t.id })} />)}
      </span>
      <Avatar />
    </header>
  );
}
