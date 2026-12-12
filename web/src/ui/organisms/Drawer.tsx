// A panel from the bottom edge that leaves the page usable (the job log).
import { Drawer as MDrawer, ScrollArea } from '@mantine/core';
import { useBackCloses } from '../../lib/back';

export function Drawer({ opened, onClose, title, children }: { opened: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  useBackCloses(opened, onClose);
  return <MDrawer opened={opened} onClose={onClose} position="bottom" size="42vh" title={title} withOverlay={false} lockScroll={false} trapFocus={false}>
    <ScrollArea h="calc(42vh - 70px)">{children}</ScrollArea>
  </MDrawer>;
}
