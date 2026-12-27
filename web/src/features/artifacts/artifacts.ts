// An image's artifacts (app/artifacts.py): the pictures kept on the way to it, in order, read when the side panel
// shows their group. Each can be compared with the image as if it were one (asCard).
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import { create } from 'zustand';
import { isVideo } from '../../lib/format';
import { session } from '../../store/session';
import { toast } from '../../ui';
import type { Card } from '../../api/types';
import type { components } from '../../api/schema';

export type Artifact = components['schemas']['Artifact'];
export const ARTIFACTS = 'artifacts';

const asked = (iid: number) => ({ queryKey: [ARTIFACTS, iid], staleTime: 60_000,
  queryFn: () => ok(client.GET('/api/images/{iid}/artifacts', { params: { path: { iid } } })) });
export const useArtifacts = (iid: number) => useQuery(asked(iid));
/** What a job not done yet is made from: its result's artifacts, before there is a result. */
export const useJobArtifacts = (job: string | null | undefined) => useQuery({ queryKey: [ARTIFACTS, 'job', job], staleTime: 60_000, enabled: !!job,
  queryFn: () => ok(client.GET('/api/queue/{job}/artifacts', { params: { path: { job: job! } } })) });
export const useArtifact = (aid: number | null) => useQuery({ queryKey: [ARTIFACTS, 'one', aid], enabled: aid != null,
  queryFn: () => ok(client.GET('/api/artifacts/{aid}', { params: { path: { aid: aid! } } })) });
/** An artifact's file in the gallery as an image of its own; that image's id. */
export async function addToGallery(aid: number): Promise<number> {
  const { id } = await ok(client.POST('/api/artifacts/{aid}/gallery', { params: { path: { aid } } }));
  void queryClient.invalidateQueries({ queryKey: [ARTIFACTS] });
  refresh.images();
  return id;
}
/** Whether an artifact can be set beside its image: a picture beside a picture, a video beside a video. */
export const comparable = (d: Card, a: Artifact) => !a.sound && isVideo(d.path) === !!a.video;
/** The artifact whose details are shown (ArtifactWindow). */
export const useShownArtifact = create<{ id: number | null }>(() => ({ id: null }));
/** An artifact's details: the gallery's own side panel when the gallery has the same file, else a window. */
export const showArtifact = (a: Artifact) => {
  if (a.image != null) session().set({ detail: { kind: 'image', id: a.image } });
  else useShownArtifact.setState({ id: a.id });
};
/** An earlier version back in the gallery (a kept original, a video before an extension). */
export async function restoreArtifact(aid: number) {
  await ok(client.POST('/api/artifacts/{aid}/restore', { params: { path: { aid } } }));
  void queryClient.invalidateQueries({ queryKey: [ARTIFACTS] });
  refresh.images();
  toast('The earlier version is back in the gallery.');
}
/** Artifacts deleted for good: gone from the image's list at once, then from the server (put back if it refuses). */
export async function deleteArtifacts(iid: number, ids: number[]) {
  const key = [ARTIFACTS, iid], was = queryClient.getQueryData<Artifact[]>(key);
  queryClient.setQueryData<Artifact[]>(key, l => l?.filter(a => !ids.includes(a.id)));
  try {
    await ok(client.POST('/api/artifacts/delete', { body: { ids } }));
  } catch (e) {
    queryClient.setQueryData(key, was);
    throw e;
  }
  void queryClient.invalidateQueries({ queryKey: [ARTIFACTS] });
  refresh.images();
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
