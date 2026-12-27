// Files of one's own added to the gallery (a scanned photograph, a picture or video made elsewhere): picked with the
// toolbar's button, or dropped on the gallery. Each goes to the server as it is (app/adding.py); it shows in the
// gallery once the server has read it, like a new result.
import { ApiError, client, ok } from '../../api/client';
import { onEvent } from '../../lib/events';
import { askText, toast, toastError, working } from '../../ui';
import { setParam, ui } from '../../store/ui';
import { plural } from '../../lib/format';
import { kinds } from '../../lib/kinds';

/** What the gallery takes from a device: pictures, videos, and the files of the kinds extensions add. */
export const accepted = () => [ACCEPT, ...kinds.all().filter(k => k.id !== 'images' && k.id !== 'videos').flatMap(k => k.ext)].join(',');
/** Pictures and videos: what a task starts from. */
export const ACCEPT = 'image/png,image/jpeg,image/webp,image/bmp,image/tiff,image/gif,video/mp4,video/webm,video/quicktime,video/x-matroska,.mkv,.mov';

async function send(f: File, collection: string): Promise<string> {
  const q = new URLSearchParams({ name: f.name, ...(collection ? { collection } : {}) });
  const r = await fetch(`/api/images/add?${q}`, { method: 'POST', body: f, headers: { 'content-type': f.type || 'application/octet-stream' } });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new ApiError(typeof body.detail === 'string' ? body.detail : `${r.status} ${r.statusText}`, r.status);
  }
  return ((await r.json()) as { sha256: string }).sha256;
}

/** One file added, and the image it became: known once the server has read the file, which it says (image.arrived). */
export async function addOne(f: File): Promise<number> {
  const sha = await send(f, '');
  const look = async () => (await ok(client.GET('/api/images/added/{sha}', { params: { path: { sha } } }))).id ?? null;
  return new Promise<number>((done, fail) => {
    let over = false;
    const end = (go: () => void) => { if (over) return; over = true; stop(); clearTimeout(t); go(); };
    const check = () => void look().then(id => { if (id != null) end(() => done(id)); }, () => {});
    const stop = onEvent(['image.arrived', 'image.moved', 'stream.back'], check);
    const t = setTimeout(() => end(() => fail(new Error('The file was added, but it is taking long to show up. Look for it in the gallery.'))), 60_000);
    check();
  });
}

/** Asks which collection they go in (the one the gallery is filtered to, to start with), then adds them one after
 * another. A file that is refused is named with why; the others are added all the same. */
export async function addFiles(files: File[]): Promise<void> {
  if (!files.length) return;
  const shown = ui().f.collection;
  const collection = await askText({ title: `Add ${plural(files.length, 'file')} to the gallery`, action: 'Add',
    message: 'Pictures are kept as PNG. Leave the collection empty for none.', input: { label: 'Collection', value: shown?.length === 1 ? shown[0] : '' } });
  if (collection == null) return;
  const done = working(`Adding ${plural(files.length, 'file')}`);
  let added = 0;
  const refused: string[] = [];
  for (const f of files) {
    try { await send(f, collection.trim()); added++; } catch (e) { refused.push(`${f.name}: ${e instanceof Error ? e.message : String(e)}`); }
  }
  done();
  if (added) {
    // a photograph carries no workflow: a gallery showing only files with metadata would never show what was just added
    const hidden = (ui().p.meta ?? 'with') === 'with';
    if (hidden) setParam('meta', '');
    toast(`${plural(added, 'file')} added. ${added === 1 ? 'It shows' : 'They show'} in the gallery in a moment.${hidden ? ' The gallery now shows files without metadata too.' : ''}`);
  }
  if (refused.length) toastError(new Error(refused.slice(0, 3).join(' · ') + (refused.length > 3 ? ` · and ${refused.length - 3} more` : '')));
}

const carriesFiles = (e: { dataTransfer: DataTransfer | null }) => !!e.dataTransfer && [...e.dataTransfer.types].includes('Files');

/** What makes an element take files dropped on it from the device (never a card dragged within the page). */
export const dropFiles = {
  onDragOver: (e: React.DragEvent) => { if (carriesFiles(e)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; } },
  onDrop: (e: React.DragEvent) => { if (carriesFiles(e)) { e.preventDefault(); void addFiles([...e.dataTransfer.files]); } },
};
