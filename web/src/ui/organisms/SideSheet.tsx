// A sheet from the left edge, over the page, for what a phone has no column for (the gallery's filters).
import { Drawer as MDrawer } from '@mantine/core';
import { useOverlay } from './overlay';
import s from './SideSheet.module.css';

export function SideSheet({ opened, onClose, title, children }: { opened: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  useOverlay(opened, onClose);
  return <MDrawer opened={opened} onClose={onClose} position="left" size="88%" title={title} classNames={{ body: s.body, header: s.header }} closeButtonProps={{ 'aria-label': 'Close' }}>
    {children}
  </MDrawer>;
}
