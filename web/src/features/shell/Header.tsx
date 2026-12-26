// The top bar: the tabs, the work tabs beside them, the apps' icons, and the avatar with the menu (Tools, Library, Settings, a scan of
// the file system...). What is happening is in the status bar along the bottom.
import { BAR_TABS } from '../../app/tabs';
import { useAccess, useRoot } from '../../app/who';
import { apps, closeWork, openApp, useWork, workOf, type AppDef } from '../../app/work';
import { useUi } from '../../store/ui';
import { Icon, IconButton, showMenu, showMenuAt, type MenuEntry } from '../../ui';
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

/** What is being worked on in an app of its own (app/work.ts): a tab each, closed with its cross or a middle click. */
/** A right click on an app's icon or on one of its tabs. */
const appMenu = (a: AppDef, more: MenuEntry[] = []) => (e: React.MouseEvent) => {
  const entries = [...more, ...(more.length && a.menu ? ['-' as const] : []), ...(a.menu?.() ?? [])];
  if (entries.length) { e.preventDefault(); showMenu(e.clientX, e.clientY, entries); }
};

function WorkTabs() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set);
  return useWork().map((w, i) => <span key={w.id} className={s.work} data-first={!i || undefined} data-on={tab === w.id || undefined} onContextMenu={appMenu(w.def, [{ label: 'Close', run: () => closeWork(w.id) }])}>
    <button role="tab" data-tab={w.id} className={s.tab} aria-selected={tab === w.id} title={w.title === w.def.label ? w.title : `${w.title} (${w.def.label})`}
      onClick={() => set({ tab: w.id })} onAuxClick={e => { if (e.button === 1) closeWork(w.id); }}><Icon name={w.def.icon} size={15} /><span className={s.title}>{w.title}</span></button>
    <button type="button" className={s.shut} aria-label={`Close ${w.title}`} onClick={() => closeWork(w.id)}>×</button>
  </span>);
}

export function Header() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set), programs = apps.use();
  return (
    <header className={s.header}>
      <h1 className={s.brand}>ComfyShelf</h1>
      <NewTaskButton />
      <nav className={s.tabs} role="tablist">
        {BAR_TABS.map(({ id, label, Badge }) => <button key={id} role="tab" data-tab={id} className={s.tab} aria-selected={tab === id} onClick={() => set({ tab: id })}>
          {label}{Badge && <Badge />}
        </button>)}
        <WorkTabs />
      </nav>
      <span className={s.spacer} />
      <Space />
      <span className={s.tools}>
        {programs.map(a => <IconButton key={a.id} icon={a.icon} iconSize={20} size={36} label={a.label} data-tab={a.id}
          aria-pressed={workOf(tab)?.app.id === a.id} onClick={() => openApp(a.id)} onContextMenu={appMenu(a)} />)}
      </span>
      <Avatar />
    </header>
  );
}
