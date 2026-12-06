// A button that opens a small panel under it (a list of downloads, a few details): closed by a click outside or Esc.
import { Popover } from '@mantine/core';
import { Button, type ButtonProps } from '../atoms';

export function PopoverButton({ label, width = 360, children, ...button }: { label: React.ReactNode; width?: number; children: React.ReactNode } & Omit<ButtonProps, 'children'>) {
  return <Popover position="bottom-end" width={width} shadow="md" withinPortal>
    <Popover.Target><Button {...button}>{label}</Button></Popover.Target>
    <Popover.Dropdown>{children}</Popover.Dropdown>
  </Popover>;
}
