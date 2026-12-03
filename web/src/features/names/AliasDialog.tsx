// The naming window: an alias for the prompts of a selection (gallery or queue). An existing alias joins
// that group; empty removes it.
import { useEffect, useState } from 'react';
import { Group, Stack, Text } from '@mantine/core';
import { useSession } from '../../store/session';
import { Button, Dialog, Hint, Suggest, toast, toastError } from '../../ui';
import { useAliasOptions } from './useAliasOptions';

export function AliasDialog() {
  const req = useSession(s => s.alias), set = useSession(s => s.set);
  const [value, setValue] = useState('');
  const options = useAliasOptions();
  useEffect(() => { if (req) setValue(req.current); }, [req]);
  const close = () => set({ alias: null });
  const ok = async () => {
    if (!req) return;
    close();
    try { const r = await req.save(value.trim()); toast(r.alias ? `Named “${r.alias}”` : 'Alias removed'); } catch (e) { toastError(e); }
  };
  return (
    <Dialog opened={!!req} onClose={close} title={req && req.hashes.length > 1 ? `Name ${req.hashes.length} prompts` : 'Name prompt'} size="sm">
      <Stack gap="sm">
        <Text size="sm" c="dimmed">{req?.text}</Text>
        <Suggest data-autofocus aria-label="Alias" value={value} onChange={setValue} data={options}
          onKeyDown={e => { if (e.key === 'Enter' && !e.defaultPrevented) ok(); }} />
        <Hint>Existing alias: joins that group. Empty: removes it.</Hint>
        <Group justify="flex-end"><Button onClick={close}>Cancel</Button><Button tone="primary" onClick={ok}>Save</Button></Group>
      </Stack>
    </Dialog>
  );
}
