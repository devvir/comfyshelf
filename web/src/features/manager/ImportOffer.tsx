// The first visits: a ComfyUI install found on this machine, and whether to bring it in (once answered, not again;
// Tools > Import does it any time).
import { useEffect, useState } from 'react';
import { Group } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { goTool } from '../../app/nav';
import { Button, Code, Dialog, Dropdown, Hint } from '../../ui';
import { bringIn } from './actions';
import { ImportRows } from './ImportRows';

const answered = async () => {
  await ok(client.POST('/api/manager/import/offer', { body: { offered: true } }));
  queryClient.setQueryData(['import-offer'], { offer: false, folders: [] });
};

export function ImportOffer() {
  const { data } = useQuery({ queryKey: ['import-offer'], queryFn: () => ok(client.GET('/api/manager/import/offer')), staleTime: Infinity, retry: false });
  const [folder, setFolder] = useState<string | null>(null);
  const [c, setC] = useState<components['schemas']['ImportCheck'] | null>(null);
  const pick = folder ?? data?.folders[0] ?? null;
  useEffect(() => {
    if (!data?.offer || !pick) return;
    setC(null);
    ok(client.GET('/api/manager/import', { params: { query: { folder: pick } } })).then(setC, () => setC(null));
  }, [data?.offer, pick]);
  if (!data?.offer || !pick) return null;
  return <Dialog opened onClose={answered} title="Import your ComfyUI?" size={560}>
    {data.folders.length > 1 ? <Dropdown data={data.folders} value={pick} onChange={setFolder} aria-label="ComfyUI folder" />
      : <Code>{pick}</Code>}
    {c?.comfyui ? <ImportRows c={c} /> : <Hint mt="sm">Checking the folder...</Hint>}
    <Group justify="flex-end" mt="md">
      <Button onClick={answered}>Not now</Button>
      <Button tone="primary" disabled={!c?.comfyui} onClick={async () => { await answered(); await bringIn(pick); goTool('import'); }}>Import</Button>
    </Group>
  </Dialog>;
}
