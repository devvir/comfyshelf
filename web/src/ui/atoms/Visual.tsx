// What isn't text or a control: a thumbnail, a notice (an error, a warning), progress, a tooltip over
// anything, an expand arrow, a table, and an accordion of groups.
import { Accordion as MAccordion, Alert, Image, Progress, Tooltip, type AccordionProps, type ImageProps, type ProgressProps } from '@mantine/core';
import s from './atoms.module.css';
import t from './Table.module.css';

export const Thumb = ({ src, w = 96, ...p }: ImageProps & { src: string | null; w?: number }) =>
  <Image src={src} w={w} radius="md" alt="" className={s.thumb} {...p} />;

/** A message in a box. tone: error (can't go on), warn (can, but), info. */
/** A message that stays: an error, a warning, something to know. Room above and below, so it never sits on the
 * control it answers. */
export function Notice({ tone = 'error', title, children, className }: { tone?: 'error' | 'warn' | 'info'; title?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return <Alert color={tone === 'error' ? 'red' : tone === 'warn' ? 'yellow' : 'blue'} title={title} className={className} my="md">{children}</Alert>;
}

export const ProgressBar = (p: ProgressProps) => <Progress size="sm" {...p} />;

/** A tooltip over anything (text, a tag); controls carry their own (IconButton). */
export function Tip({ label, children }: { label: React.ReactNode; children: React.ReactElement }) {
  return label ? <Tooltip label={label}>{children}</Tooltip> : children;
}

/** ▸ / ▾: shows or hides what's under a row. */
export function ExpandButton({ open, onToggle, label, className }: { open: boolean; onToggle: () => void; label: string; className?: string }) {
  return <button type="button" className={`${t.expand} ${className || ''}`} aria-expanded={open} aria-label={label} title={label}
    onClick={e => { e.stopPropagation(); onToggle(); }}>{open ? '▾' : '▸'}</button>;
}

/** A list as rows and columns. fixed: column widths from a colgroup. The cell text helpers: tableText. */
/** stacked: on a phone each row is a block of its cells (a cell with data-row takes a line, data-end sits at the end
 *  of its line, data-label names its column). For tables too wide for a narrow screen. */
export function Table({ fixed, stacked, className, ...p }: React.ComponentPropsWithoutRef<'table'> & { fixed?: boolean; stacked?: boolean }) {
  return <table className={`${t.list} ${fixed ? t.fixed : ''} ${stacked ? t.stacked : ''} ${className || ''}`} {...p} />;
}
export const tableText = { prompt: t.t, negative: t.neg, folder: t.dir, ellipsis: t.ellipsis };

/** Groups that open and close (several at once), each a header line and its content. */
export function Accordion({ value, onChange, children }: { value: string[]; onChange: (v: string[]) => void; children: React.ReactNode }) {
  return <MAccordion multiple variant="separated" value={value} onChange={onChange}>{children}</MAccordion>;
}
Accordion.Item = MAccordion.Item as typeof MAccordion.Item;
Accordion.Control = MAccordion.Control as typeof MAccordion.Control;
Accordion.Panel = MAccordion.Panel as typeof MAccordion.Panel;
export type { AccordionProps };

/** A small count beside a label (a tab's queue); `off` greys it (a state rather than a count). */
export const Count = ({ off, children }: { off?: boolean; children: React.ReactNode }) =>
  <span className={s.count} data-off={off || undefined}>{children}</span>;
