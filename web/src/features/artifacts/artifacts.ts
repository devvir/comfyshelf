// An image's artifacts (app/artifacts.py): the pictures kept on the way to it, in order, read when the side panel
// shows their group. Each can be compared with the image as if it were one (asCard).
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import type { Card } from '../../api/types';
import type { components } from '../../api/schema';

export type Artifact = components['schemas']['Artifact'];
export const ARTIFACTS = 'artifacts';

export const useArtifacts = (iid: number) => useQuery({ queryKey: [ARTIFACTS, iid], staleTime: 60_000,
  queryFn: () => ok(client.GET('/api/images/{iid}/artifacts', { params: { path: { iid } } })) });

/** An artifact as a card of its image: the image's settings, the artifact's picture and size (Compare lists the size
 * when it differs). Its id is out of the images' range, so nothing mistakes it for one. */
export const asCard = (image: Card, a: Artifact): Card => ({ ...image, id: -1e9 - a.id, file: a.file, thumb: a.thumb,
  width: a.width ?? image.width, height: a.height ?? image.height });
