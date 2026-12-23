// The settings a window keeps out of sight: a button that says how many of them were changed, and a small window
// that holds them. The window stays short and looks the same whatever the workflow.
import { useState } from 'react';
import { Button, Group } from '../atoms';
import { FormGrid } from '../molecules';
import { Dialog, DialogBody } from './Dialog';

export function MoreSettings({ changed, children }: { changed: number; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const empty = !children || (Array.isArray(children) && !children.length);
  return <>
    <Button tone="default" size="compact-sm" disabled={empty} onClick={() => setOpen(true)}
      title={empty ? 'This workflow has no other settings' : 'Settings changed less often'}>
      {changed ? `More settings (${changed} changed)` : 'More settings'}</Button>
    <Dialog opened={open && !empty} onClose={() => setOpen(false)} title="More settings" size={520} onTop>
      <DialogBody><FormGrid>{children}</FormGrid>
        <Group justify="flex-end" mt="md"><Button tone="primary" onClick={() => setOpen(false)}>Done</Button></Group></DialogBody>
    </Dialog>
  </>;
}
