// The avatar at the top right: the user's initial (an icon on a ComfyShelf without sign-in), and the menu behind
// it (app/menu.ts), in its parts. A mark on it says a tool wants something looked at.
import { menuFor } from '../../app/menu';
import { useAccess, useRoot } from '../../app/who';
import { showMenuAt, type MenuEntry, Icon } from '../../ui';
import { Alerts } from '../tools/tab';
import s from './Header.module.css';

export function Avatar() {
  const { data: a } = useAccess(), root = useRoot();
  const name = a?.signed_in ? a.user?.name : undefined;
  const open = (el: Element) => {
    const entries: MenuEntry[] = name ? [{ h: name }] : [];
    let part = -1;
    for (const m of menuFor(a, root)) {
      if (part !== -1 && m.section !== part) entries.push('-');
      part = m.section;
      entries.push({ id: `menu.${m.id}`, label: m.label, run: m.run, title: m.title });
    }
    showMenuAt(el, entries);
  };
  return <button type="button" className={s.avatar} aria-label="Menu" title={name ?? 'Menu'} onClick={e => open(e.currentTarget)}>
    {name ? <span className={s.initial}>{name[0].toUpperCase()}</span> : <Icon name="account" size={22} />}
    <span className={s.alert}><Alerts /></span>
  </button>;
}
