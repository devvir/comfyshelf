// A download's state as every list reads it, and pausing: a download on its way stops where it is and keeps what it
// fetched (through a restart too); Resume goes on from there. Every list of downloads uses these, so a download
// paused in one is paused in all at once.
import { client, errorText, ok } from '../../api/client';
import { hopeful, over } from '../../api/hopeful';
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { Group, IconButton, ProgressBar, toast } from '../../ui';

type Download = components['schemas']['ModelDownload'];

/** On its way: queued or downloading. */
export const active = (d: Download) => d.state === 'queued' || d.state === 'downloading';
/** On its way or paused: its file is taken (not offered for download again). */
export const held = (d: Download) => active(d) || d.state === 'paused';

const again = () => queryClient.invalidateQueries({ queryKey: [K.downloads] });
const set = (ids: (d: Download) => boolean, state: string) => over(K.downloads, (ds: Download[] | undefined) => ds?.map(x => ids(x) ? { ...x, state } : x));

export async function pauseDownload(d: Download) {
  try { await hopeful([set(x => x.id === d.id, 'paused')], () => ok(client.POST('/api/explore/downloads/{did}/pause', { params: { path: { did: d.id } } }))); }
  catch (e) { toast(errorText(e)); }
  await again();
}

export async function resumeDownload(d: Download) {
  try { await hopeful([set(x => x.id === d.id, 'downloading')], () => ok(client.POST('/api/explore/downloads/{did}/resume', { params: { path: { did: d.id } } }))); }
  catch (e) { toast(errorText(e)); }
  await again();
}

export async function pauseAll() {
  try { await hopeful([set(active, 'paused')], () => ok(client.POST('/api/explore/downloads/pause'))); }
  catch (e) { toast(errorText(e)); }
  await again();
}

export async function resumeAll() {
  try { await hopeful([set(x => x.state === 'paused', 'downloading')], () => ok(client.POST('/api/explore/downloads/resume'))); }
  catch (e) { toast(errorText(e)); }
  await again();
}

/** A held download's bar, with Pause or Resume beside it. w: the bar's width (it fills the row without). */
export function DownloadProgress({ d, w }: { d: Download; w?: number }) {
  const paused = d.state === 'paused';
  return <Group gap={4} wrap="nowrap" style={w ? undefined : { flex: 1 }}>
    <ProgressBar w={w} style={w ? undefined : { flex: 1 }} value={d.total ? 100 * d.done / d.total : 0} animated={!paused && !d.total}
      aria-label={`${paused ? 'Paused' : 'Downloading'} ${d.filename}`} />
    <IconButton icon={paused ? 'play' : 'pause'} size="sm" label={paused ? 'Resume' : 'Pause'} onClick={() => void (paused ? resumeDownload(d) : pauseDownload(d))} />
  </Group>;
}
