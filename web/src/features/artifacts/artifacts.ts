// An image's artifacts (app/artifacts.py): the pictures kept on the way to it, in order, read when the side panel
// shows their group. Each can be compared with the image as if it were one (asCard).
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import { toast } from '../../ui';
import type { Card } from '../../api/types';
import type { components } from '../../api/schema';

export type Artifact = components['schemas']['Artifact'];
export const ARTIFACTS = 'artifacts';

const asked = (iid: number) => ({ queryKey: [ARTIFACTS, iid], staleTime: 60_000,
  queryFn: () => ok(client.GET('/api/images/{iid}/artifacts', { params: { path: { iid } } })) });
export const useArtifacts = (iid: number) => useQuery(asked(iid));
/** An image's artifacts, outside a view (a menu as it opens). */
export const artifactsOf = (iid: number): Promise<Artifact[]> => queryClient.fetchQuery(asked(iid)).catch(() => []);
/** The last version of a video before its last extension: undone, it comes back; tried again, it is the start. */
export const lastBefore = (list: Artifact[]) => [...list].reverse().find(a => a.kind === 'extended');
/** An earlier version back in the gallery (a kept original, a video before an extension). */
export async function restoreArtifact(aid: number) {
  await ok(client.POST('/api/artifacts/{aid}/restore', { params: { path: { aid } } }));
  void queryClient.invalidateQueries({ queryKey: [ARTIFACTS] });
  refresh.images();
  toast('The earlier version is back in the gallery.');
}
/** An extension undone: the video before back in the gallery, this one in the trash. */
export async function undoExtension(iid: number) {
  await ok(client.POST('/api/images/{iid}/undo-extension', { params: { path: { iid } } }));
  void queryClient.invalidateQueries({ queryKey: [ARTIFACTS] });
  refresh.images();
  toast('The extension is in the trash. The video before it is back in the gallery.');
}

/** An artifact as a card of its image: the image's settings, the artifact's picture and size (Compare lists the size
 * when it differs). Its id is out of the images' range, so nothing mistakes it for one. */
export const asCard = (image: Card, a: Artifact): Card => ({ ...image, id: -1e9 - a.id, file: a.file, thumb: a.thumb,
  width: a.width ?? image.width, height: a.height ?? image.height });
