// Text pieces with one look each: a section's heading, a hint under a field, a tag beside a name, a block
// of prompt text, inline code, a link, and a clickable bit of text.
import { forwardRef, useLayoutEffect, useRef } from 'react';
import { Anchor, Code as MCode, Text, UnstyledButton } from '@mantine/core';
import s from './atoms.module.css';

/** A heading over a group of fields or rows. tone: accent (settings, forms) or muted (lists); aside: words after it;
 * extra: controls at its right end; apart: more room above (a second list on a page). */
export function SectionTitle({ children, tone = 'muted', aside, extra, as = 'h3', apart }: {
  children: React.ReactNode; tone?: 'accent' | 'muted'; aside?: React.ReactNode; extra?: React.ReactNode; as?: 'h3' | 'h4'; apart?: boolean }) {
  const H = as;
  return <H className={s.title} data-tone={tone} data-apart={apart || undefined}>{children}{aside && <small>{aside}</small>}{extra && <span className={s.extra}>{extra}</span>}</H>;
}

/** A few words under or beside a field. tone: ok and error replace it for a moment (Saved, a reason). */
export function Hint({ children, tone, className, mt }: { children?: React.ReactNode; tone?: 'ok' | 'error'; className?: string; mt?: string | number }) {
  return <Text size="xs" className={className} mt={mt} c={tone === 'error' ? 'red.4' : tone === 'ok' ? 'green.4' : 'dimmed'}>{children}</Text>;
}

/** A small label beside a name ("unnamed", "exact", "repeat"). */
export function Tag({ children, tone = 'accent', title }: { children: React.ReactNode; tone?: 'accent' | 'info' | 'warn'; title?: string }) {
  return <span className={s.tag} data-tone={tone} title={title}>{children}</span>;
}

/** A prompt, a graph: code font, kept as written, scrolls when long. */
/** follow: a log: kept scrolled to its end as lines come, unless scrolled up to read (then left where it is). */
const FILL: React.CSSProperties = { flex: 1, minHeight: 0, maxHeight: 'none' };
/** maxHeight: it scrolls past it; fill: it takes the rest of a column (a panel's body) and scrolls within it. */
export function TextBlock({ children, maxHeight, follow, fill }: { children: React.ReactNode; maxHeight?: number | string; follow?: boolean; fill?: boolean }) {
  const el = useRef<HTMLDivElement>(null), atEnd = useRef(true);
  useLayoutEffect(() => { if (follow && atEnd.current && el.current) el.current.scrollTop = el.current.scrollHeight; }, [follow, children]);
  // text to read, and to take: a finger held on it selects it, and the menu is the browser's own (Copy), never the
  // one of what the block is in (lib/press.ts leaves it alone; a right click or a phone's own menu event stops here)
  return <div ref={el} className={s.block} style={fill ? FILL : maxHeight ? { maxHeight } : undefined}
    data-press="own" onContextMenu={e => e.stopPropagation()}
    onScroll={follow ? e => { const d = e.currentTarget; atEnd.current = d.scrollHeight - d.scrollTop - d.clientHeight < 24; } : undefined}>{children}</div>;
}

export const Code = ({ children }: { children: React.ReactNode }) => <MCode>{children}</MCode>;

/** A link; external ones open in a new tab. */
export function Link({ href, children, size }: { href: string; children: React.ReactNode; size?: string }) {
  return <Anchor href={href} target="_blank" rel="noopener" c="sky.4" size={size}>{children}</Anchor>;
}

/** Text that does something when clicked (a hash that shows its prompt, a link-like action). */
export const Clickable = forwardRef<HTMLButtonElement, React.ComponentPropsWithoutRef<'button'> & { link?: boolean }>(function Clickable({ link, className, ...p }, ref) {
  return <UnstyledButton ref={ref} className={`${link ? s.link : ''} ${className || ''}`} {...p} />;
});
