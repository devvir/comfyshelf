// A titled group of form rows; sections one after another are divided by a line.
import { SectionTitle } from '../atoms';
import { FormGrid } from '../molecules';
import s from './FormSection.module.css';

export function FormSection({ title, labelWidth, children }: { title?: React.ReactNode; labelWidth?: number | 'auto'; children: React.ReactNode }) {
  return <section className={s.section}>
    {title && <SectionTitle tone="accent">{title}</SectionTitle>}
    <FormGrid labelWidth={labelWidth}>{children}</FormGrid>
  </section>;
}
