// A page with a sidebar of sections under headings (the Tools tab): the picked one fills the rest.
import type { ReactNode } from 'react';
import s from './NavLayout.module.css';

export interface NavItem { key: string; label: string; extra?: ReactNode }
export interface NavGroup { title: string; items: NavItem[] }

/** top: above the sections (a search). */
export function NavLayout({ groups, value, onChange, children, top }: { groups: NavGroup[]; value: string; onChange: (key: string) => void; children: ReactNode; top?: ReactNode }) {
  return <div className={s.root}>
    <nav className={s.nav} aria-label="Sections">{top && <div className={s.top}>{top}</div>}{groups.map(g => <div key={g.title} className={s.group}>
      <div className={s.heading}>{g.title}</div>
      {g.items.map(i => <button key={i.key} type="button" className={s.item} aria-current={i.key === value ? 'page' : undefined} onClick={() => onChange(i.key)}>
        <span>{i.label}</span>{i.extra}
      </button>)}
    </div>)}</nav>
    <div className={s.body}>{children}</div>
  </div>;
}
