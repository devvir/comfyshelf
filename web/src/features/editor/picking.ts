// The media picker's one request at a time: the editor asks (pickMedia), the picker window answers.
import { create } from 'zustand';
import { client, ok } from '../../api/client';

export interface PickRequest {
  kind: 'videos' | 'images' | 'all';
  many: boolean;
  done: (ids: number[]) => void;
}

export const usePicking = create<{ request: PickRequest | null }>(() => ({ request: null }));

/** The editor's media ids for images of the gallery, in the order given (those it cannot read are left out). */
export async function mediaFor(ids: number[]): Promise<string[]> {
  if (!ids.length) return [];
  const map = await ok(client.GET('/api/editor-media', { params: { query: { ids: ids.join(',') } } })) as Record<string, string>;
  return ids.map(i => map[String(i)]).filter(Boolean);
}

/** The editor's pickMedia: the gallery's videos or pictures, in a window. */
export function pickMedia(kind: string, many: boolean): Promise<string[]> {
  usePicking.getState().request?.done([]);  // one at a time: a new request answers the last one with nothing
  return new Promise(resolve => usePicking.setState({
    request: { kind: kind === 'picture' ? 'images' : kind === 'video' ? 'videos' : 'all', many,
      done: ids => { usePicking.setState({ request: null }); void mediaFor(ids).then(resolve, () => resolve([])); } },
  }));
}
