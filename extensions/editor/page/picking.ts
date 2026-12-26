// The gallery's files as the editor's media.
import { call, pick } from 'comfyshelf';

export const API = '/api/x/editor';

/** The editor's media ids for files of the gallery, in the order given (those it cannot read are left out). */
export async function mediaFor(ids: number[]): Promise<string[]> {
  if (!ids.length) return [];
  const map = await call<Record<string, string>>('GET', `${API}/media?ids=${ids.join(',')}`);
  return ids.map(i => map[String(i)]).filter(Boolean);
}

/** The editor's pickMedia: the gallery's videos or pictures, in a window. */
export async function pickMedia(kind: string, many: boolean): Promise<string[]> {
  const cards = await pick({ title: many ? 'Add media' : 'Choose media', kind: kind === 'picture' ? 'images' : kind === 'video' ? 'videos' : 'all', many });
  return mediaFor(cards.map(c => c.id)).catch(() => []);
}
