// Pages beside a list of their names: a sidebar on a wide screen, tabs across the top on a phone. Fixed
// height, so switching pages moves nothing; a long page scrolls inside.
import { Tabs } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { Icon, type IconName } from '../atoms';
import s from './SidebarLayout.module.css';

export interface SidebarPage { key: string; label: string; icon?: IconName; content: React.ReactNode }

export const usePhone = () => !!useMediaQuery('(max-width: 48em)');

export function SidebarLayout({ pages, value, onChange }: { pages: SidebarPage[]; value: string | null; onChange: (key: string) => void }) {
  const phone = usePhone();
  const current = value && pages.some(p => p.key === value) ? value : pages[0]?.key;
  return <Tabs value={current} onChange={v => v && onChange(v)} orientation={phone ? 'horizontal' : 'vertical'}
    classNames={{ root: s.root, list: s.list, tab: s.tab, tabLabel: s.tabLabel, panel: s.panel }}>
    <Tabs.List>{pages.map(p => <Tabs.Tab key={p.key} value={p.key} leftSection={p.icon && <Icon name={p.icon} size={16} />}>{p.label}</Tabs.Tab>)}</Tabs.List>
    {pages.map(p => <Tabs.Panel key={p.key} value={p.key}>{p.content}</Tabs.Panel>)}
  </Tabs>;
}
