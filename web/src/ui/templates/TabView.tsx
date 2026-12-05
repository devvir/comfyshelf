// A tab's page: a sticky toolbar over the content. flush: the content fills the rest, edge to edge (a canvas).
// strip: a row under the toolbar (document tabs).
import { Group } from '@mantine/core';
import s from './TabView.module.css';

export function TabView({ tools, children, flush, strip }: { tools: React.ReactNode; children: React.ReactNode; flush?: boolean; strip?: React.ReactNode }) {
  return <div className={flush ? s.flushView : s.view}><Group className={s.tools} gap="md" wrap="nowrap">{tools}</Group>{strip}
    <div className={flush ? s.flushBody : s.body}>{children}</div></div>;
}
