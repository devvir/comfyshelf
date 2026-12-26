// A movie's script as it is being written on the page: plain functions, no server.
import type { Member, Movie, Shot } from './types';

/** key: this page's own name for it, which stays while it is moved, saved and given its id. */
export interface DraftScene { key: string; id?: number; place: string; shots: Shot[] }
export interface Draft {
  title: string; story: string; look: string; language: string; path: string; settings: Record<string, unknown>; music: boolean; keep: boolean; longest: number;
  cast: Member[]; scenes: DraftScene[];
}

let made = 0;
const key = () => `new-${++made}`;
/** What somebody or something can be, offered as the word is typed. */
export const WHAT = ['woman', 'man', 'girl', 'boy', 'person', 'dog', 'cat', 'place', 'room', 'street', 'car', 'object'];
export const newShot = (text = ''): Shot => ({ text, seconds: null, fixed: false });
export const newScene = (place = ''): DraftScene => ({ key: key(), place, shots: [newShot()] });
export const newMember = (x: Partial<Member> = {}): Member => ({ name: '', also: [], what: '', look: '', voice: '', picture: null, box: null, ...x });

export const draftOf = (m: Movie): Draft => ({ title: m.title, story: m.story, look: m.look, language: m.language, path: m.path, settings: m.settings, music: m.music, keep: m.keep, longest: m.longest, cast: m.cast,
  scenes: m.scenes.map(s => ({ key: `scene-${s.id}`, id: s.id, place: s.place, shots: s.shots.map(({ text, seconds, fixed }) => ({ text, seconds, fixed })) })) });

/** As it is sent. Somebody without a name yet is not sent: nothing in the script can be them. */
export const sent = (d: Draft) => ({ ...d, scenes: d.scenes.map(({ id, place, shots }) => ({ id: id ?? null, place, shots })),
  cast: d.cast.map(({ thumb: _t, file: _f, ...x }) => x) });

/** The scenes given the ids they were saved under, in the order they were sent. */
export function identified(now: Draft, keys: string[], saved: Movie): Draft {
  const ids = new Map(keys.map((k, i) => [k, saved.scenes[i]?.id]));
  return now.scenes.some(s => s.id == null && ids.get(s.key) != null) ? { ...now, scenes: now.scenes.map(s => s.id == null && ids.get(s.key) != null ? { ...s, id: ids.get(s.key) } : s) } : now;
}

/** A scene too long to be made in one go, as scenes that fit, cut between its shots. lasts: how long each shot is; longest: how
 *  long a scene may be. */
export function divided(s: DraftScene, lasts: number[], longest: number): DraftScene[] {
  const out: DraftScene[] = [{ ...s, shots: [] }];
  let at = 0;
  s.shots.forEach((x, i) => {
    if (at && at + lasts[i] > longest) { out.push({ ...newScene(s.place), shots: [] }); at = 0; }
    out.at(-1)!.shots.push(x);
    at += lasts[i];
  });
  return out;
}

/** A name of the cast changed: where the script says the old one it says the new one. Not in what is said aloud. */
export function renamed(d: Draft, was: string, now: string): Draft {
  if (!was.trim() || !now.trim() || was === now) return d;
  const find = new RegExp(`("[^"]*"|“[^”]*”|«[^»]*»)|(?<![\\p{L}\\p{N}_])${was.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![\\p{L}\\p{N}_])`, 'gu');
  const put = (t: string) => t.replace(find, (_m, quoted?: string) => quoted ?? now);
  return { ...d, look: put(d.look), story: put(d.story), scenes: d.scenes.map(s => ({ ...s, place: put(s.place), shots: s.shots.map(x => ({ ...x, text: put(x.text) })) })) };
}

/** The cast with who was taken from pictures (Cut.tsx): somebody of it as they are now, the others added. Somebody left
 *  without a name gets one of their own: Person 3. */
export function taken(d: Draft, all: { at: number | null; name: string; what: string; box: Member['box']; picture: { id: number; thumb: string | null; file: string } }[]): Draft {
  let next = d;
  for (const t of all) {
    const look = { picture: t.picture.id, box: t.box, thumb: faceOf(t.picture, t.box), file: t.picture.file };
    const was = t.at != null ? next.cast[t.at] : undefined;
    if (was) {
      const name = t.name || was.name;
      next = { ...renamed(next, was.name, name), cast: next.cast.map((m, i) => i === t.at ? { ...m, ...look, name, what: t.what } : m) };
    } else {
      let n = next.cast.length + 1;
      while (next.cast.some(m => m.name === `Person ${n}`)) n++;
      next = { ...next, cast: [...next.cast, newMember({ ...look, name: t.name || `Person ${n}`, what: t.what || (t.name ? '' : 'person') })] };
    }
  }
  return next;
}
/** How a part of a picture is shown, before the server has said it. */
const faceOf = (p: { id: number; thumb: string | null }, box: Member['box']) => box ? `/api/x/movies/faces/${p.id}?box=${box.join(',')}` : p.thumb;
