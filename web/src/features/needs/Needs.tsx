// What something needs to work and does not have (app/needs), offered: a button that says how much is missing, and a
// window with each file, its size, and how to get it. Nothing is shown while nothing is missing. An extension says what
// it needs, by name (of="movies:writing", from its manifest) or as it is written, and everything else is done here.
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient, useDownloads } from '../../api/queries';
import { useRoot } from '../../app/who';
import { onEvent } from '../../lib/events';
import { bytes } from '../../lib/format';
import { Button, Dialog, DialogBody, Hint, type Needed } from '../../ui';
import { active } from '../downloads/pausing';
import { NeededFiles } from '../manager/NeededFiles';

/** What is needed, as app/needs says it; or an extension's need by its name. */
export type Need = string | { model: string; folder: string; url: string } | { template: string; values?: Record<string, unknown> } | { nodes: string[] } | { any: Need[] } | { all: Need[] };

const KEY = 'needs', again = () => void queryClient.invalidateQueries({ queryKey: [KEY] });
onEvent(['download.ended', 'engine.back', 'engine.nodes', 'archive.changed', 'stream.back'], again);

/** What is missing of these. ready: nothing is; undefined until it is known. */
export function useNeeds(of: Need | Need[] | null) {
  const list = of == null ? [] : Array.isArray(of) ? of : [of], said = JSON.stringify(list);
  const { data } = useQuery({ queryKey: [KEY, said], enabled: list.length > 0, staleTime: 30_000, placeholderData: before => before,
    queryFn: () => ok(client.POST('/api/needs', { body: { of: JSON.parse(said) as never } })) });
  const missing: Needed[] = data?.missing ?? [];
  return { missing, ready: data && !data.unknown ? !missing.length : undefined };
}

/** The first of these needs that is met here, else the first of all: a choice to start from that works at once. */
export async function firstReady<T>(all: T[], need: (x: T) => Need): Promise<T | undefined> {
  for (const x of all) {
    const got = await ok(client.POST('/api/needs', { body: { of: [need(x)] as never } })).catch(() => null);
    if (got && !got.unknown && !got.missing.length) return x;
  }
  return all[0];
}

export function Needs({ of, size = 'compact-sm' }: { of: Need | Need[]; size?: string }) {
  const { missing } = useNeeds(of), [open, setOpen] = useState(false), root = useRoot(), { data: dl } = useDownloads(root);
  if (!missing.length && !open) return null;
  const coming = dl?.filter(d => active(d) && missing.some(m => m.name === d.filename)) ?? [], total = coming.reduce((a, d) => a + (d.total ?? 0), 0), done = coming.reduce((a, d) => a + d.done, 0);
  const files = missing.filter(m => m.where.startsWith('models/')).length, n = missing.length;
  const label = coming.length ? `Downloading ${coming.length} of ${n}${total ? ` · ${Math.floor(100 * done / total)}%` : ''}`
    : files === n ? `Download ${n === 1 ? 'the missing model' : `${n} missing models`}...` : 'Get what is missing...';
  return <>
    <Button size={size} tone={coming.length ? 'default' : 'primary'} data-needs onClick={() => setOpen(true)}>{label}</Button>
    <Dialog opened={open} onClose={() => setOpen(false)} title="What is missing" size={680}>
      <DialogBody>{missing.length ? <Listed items={missing} /> : <Hint tone="ok">Everything is here.</Hint>}</DialogBody>
    </Dialog>
  </>;
}

/** The files, each with its size once its site has said it. */
function Listed({ items }: { items: Needed[] }) {
  const urls = items.filter(m => m.where.startsWith('models/') && m.url).map(m => m.url);
  const { data } = useQuery({ queryKey: ['needs-sizes', urls], enabled: urls.length > 0, staleTime: Infinity, queryFn: () => ok(client.GET('/api/needs/sizes', { params: { query: { url: urls } } })) as Promise<Record<string, number>> });
  const total = urls.reduce((a, u) => a + (data?.[u] ?? 0), 0);
  return <>
    <NeededFiles blocking items={items.map(m => data?.[m.url] ? { ...m, size: bytes(data[m.url]) } : m)} changed={again} />
    {urls.length > 1 && total > 0 && <Hint mt="xs">{bytes(total)} in all</Hint>}
  </>;
}
