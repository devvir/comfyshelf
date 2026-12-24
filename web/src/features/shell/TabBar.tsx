// The tabs on a phone: a bar along the bottom, under the thumb, an icon and a name each (the header keeps
// the brand and the tools). On a wide screen the tabs are in the header (Header.tsx) and this is not shown.
import { BAR_TABS } from '../../app/tabs';
import { useUi } from '../../store/ui';
import { Icon } from '../../ui';
import s from './TabBar.module.css';

export function TabBar() {
  const tab = useUi(u => u.tab), set = useUi(u => u.set);
  return <nav className={s.bar} role="tablist" aria-label="Tabs">
    {BAR_TABS.map(({ id, label, icon, Badge }) => <button key={id} role="tab" data-tab={id} className={s.tab} aria-selected={tab === id} onClick={() => set({ tab: id })}>
      <span className={s.icon}><Icon name={icon} size={22} />{Badge && <span className={s.badge}><Badge /></span>}</span>{label}
    </button>)}
  </nav>;
}
