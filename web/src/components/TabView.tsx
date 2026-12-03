// A tab's page: a sticky toolbar over the content.
import { Group } from '@mantine/core';
import s from './TabView.module.css';

export const tab = s;
export function TabView({ tools, children }: { tools: React.ReactNode; children: React.ReactNode }) {
  return <div className={s.view}><Group className={s.tools} gap="md">{tools}</Group><div className={s.body}>{children}</div></div>;
}
