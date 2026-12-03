// A titled group that opens and closes from its title (the side panel's Prompt, Model, Sampling, File).
import { SectionTitle } from '../atoms';
import s from './Collapsible.module.css';

export function Collapsible({ title, open, onToggle, aside, children }: {
  title: string; open: boolean; onToggle: () => void; aside?: React.ReactNode; children: React.ReactNode }) {
  return <section className={s.box}>
    <SectionTitle as="h4" aside={!open ? aside : undefined}>
      <button type="button" className={s.toggle} aria-expanded={open} onClick={onToggle}><span className={s.chev}>{open ? '▾' : '▸'}</span>{title}</button>
    </SectionTitle>
    {open && <div className={s.body}>{children}</div>}
  </section>;
}
