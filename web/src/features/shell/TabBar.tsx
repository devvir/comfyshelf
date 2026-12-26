// The tabs on a phone: a bar along the bottom, under the thumb, an icon and a name each (the header keeps
// the brand and the tools). On a wide screen the tabs are in the header (Header.tsx) and this is not shown. What is being worked
// on in an app of its own (app/work.ts) is behind one more button, there while something is open.
import { BAR_TABS } from '../../app/tabs';
import { closeWork, useWork } from '../../app/work';
import { useUi } from '../../store/ui';
import { Icon, showMenuAt, type MenuEntry } from '../../ui';
import s from './TabBar.module.css';

export function TabBar() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set);
  return <nav className={s.bar} role="tablist" aria-label="Tabs">
    {BAR_TABS.map(({ id, label, icon, Badge }) => <button key={id} role="tab" data-tab={id} className={s.tab} aria-selected={tab === id} onClick={() => set({ tab: id })}>
      <span className={s.icon}><Icon name={icon} size={22} />{Badge && <span className={s.badge}><Badge /></span>}</span>{label}
    </button>)}
    <Work />
  </nav>;
}

function Work() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set), open = useWork();
  if (!open.length) return null;
  const now = open.find(w => w.id === tab), one = now ?? open[open.length - 1];
  const entries: MenuEntry[] = [...open.map(w => ({ label: w.title, on: w.id === tab, run: () => set({ tab: w.id }) })), '-', ...open.map(w => ({ label: `Close ${w.title}`, run: () => closeWork(w.id) }))];
  return <button role="tab" data-tab="work" className={s.tab} aria-selected={!!now} aria-label={open.length > 1 ? `${open.length} open` : one.title}
    onClick={e => open.length > 1 || now ? showMenuAt(e.currentTarget, entries) : set({ tab: one.id })}>
    <span className={s.icon}><Icon name={one.def.icon} size={22} />{open.length > 1 && <span className={s.badge}>{open.length}</span>}</span><span className={s.name}>{one.title}</span>
  </button>;
}
