// A tab's page: a sticky toolbar over the content. flush: the content fills the rest, edge to edge (a canvas).
import { Group } from '@mantine/core';
import s from './TabView.module.css';

export function TabView({ tools, children, flush }: { tools: React.ReactNode; children: React.ReactNode; flush?: boolean }) {
  return <div className={flush ? s.flushView : s.view}><Group className={s.tools} gap="md" wrap="nowrap">{tools}</Group>
    <div className={flush ? s.flushBody : s.body}>{children}</div></div>;
}
