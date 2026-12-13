// How a model download ended, wherever downloads are listed (Explore, Tools > Model downloads): what went wrong in a
// sentence, Retry and Remove, and when a site asked for an account key, where to make one and where it goes.
import { client, errorText, ok } from '../../api/client';
import { hopeful, over } from '../../api/hopeful';
import { queryClient } from '../../api/queries';
import { K } from '../../api/keys';
import type { components } from '../../api/schema';
import { session } from '../../store/session';
import { Button, Group, Link, Notice, Text, toast } from '../../ui';

export type Download = components['schemas']['ModelDownload'];

const again = () => Promise.all([queryClient.invalidateQueries({ queryKey: ['explore-downloads'] }), queryClient.invalidateQueries({ queryKey: [K.downloads] })]);

export async function retryDownload(d: Download) {
  try { await ok(client.POST('/api/explore/downloads/{did}/retry', { params: { path: { did: d.id } } })); toast(`Downloading ${d.filename}`); }
  catch (e) { toast(errorText(e)); }
  await again();
}

/** A download on its way stops; one that ended leaves the list. Shown at once in every list of downloads. */
export async function removeDownload(d: Download) {
  const going = d.state === 'downloading' || d.state === 'queued';
  const change = (ds: Download[] | undefined) => going ? ds?.map(x => x.id === d.id ? { ...x, state: 'cancelled' } : x) : ds?.filter(x => x.id !== d.id);
  try { await hopeful([over('explore-downloads', change), over(K.downloads, change)], () => ok(client.DELETE('/api/explore/downloads/{did}', { params: { path: { did: d.id } } }))); }
  catch (e) { toast(errorText(e)); }
  await again();
}

/** A failed or cancelled download: why, and what can be done. compact: one line (a small list). */
export function DownloadEnd({ d, compact }: { d: Download; compact?: boolean }) {
  const actions = <Group gap={6} wrap="nowrap">
    <Button size="compact-xs" onClick={() => retryDownload(d)}>Retry</Button>
    <Button size="compact-xs" onClick={() => removeDownload(d)}>Remove</Button>
  </Group>;
  const why = d.state === 'cancelled' ? 'The download was cancelled.' : d.error || 'The download failed.';
  if (!d.key || compact) return <Group gap={8} wrap="nowrap" justify="space-between">
    <Text size="xs" c={d.state === 'failed' ? 'red' : 'dimmed'}>{why}</Text>{actions}</Group>;
  return <Notice tone="warn" title={why}>
    <Text size="sm">The key is free. Sign in to {d.site}, or make a free account. Create an API key on your
      {d.key_page ? <> <Link href={d.key_page}>account page</Link></> : ' account page'}. Paste the key in Settings, under ComfyUI, Downloads, then
      press Retry.</Text>
    <Group gap={6} mt="xs">
      <Button size="compact-sm" onClick={() => session().set({ settings: true, settingsPage: 'ComfyUI' })}>Open Settings</Button>
      <Button size="compact-sm" tone="primary" onClick={() => retryDownload(d)}>Retry</Button>
      <Button size="compact-sm" onClick={() => removeDownload(d)}>Remove</Button>
    </Group>
  </Notice>;
}
