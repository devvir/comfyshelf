// A movie's script as it is being written on the page: plain functions, no server.
import { KINDS, type Is } from './kinds';
import type { Brief, Member, Movie, Shot } from './types';

/** key: this page's own name for it, which stays while it is moved, saved and given its id. */
export interface DraftScene { key: string; id?: number; place: string; about: string; around: string; seconds: number | null; still: number | null; own: string | null; seed?: number; shots: Shot[] }
export interface Draft {
  title: string; story: string; look: string; language: string; path: string; settings: Record<string, unknown>; music: boolean; keep: boolean; longest: number; brief: Brief; official: boolean;
  cast: Member[]; scenes: DraftScene[];
}

let made = 0;
const key = () => `new-${++made}`;
/** What somebody or something can be, offered as the word is typed. */
export const newShot = (text = ''): Shot => ({ text, seconds: null, fixed: false });
export const newScene = (place = ''): DraftScene => ({ key: key(), place, about: '', around: '', seconds: null, still: null, own: null, shots: [newShot()] });
export const newMember = (x: Partial<Member> = {}): Member => ({ kind: 'person', name: '', also: [], what: '', look: '', voice: '', picture: null, cut: '', box: null, ...x });

const shotOf = ({ lasts: _l, ...x }: Shot): Shot => x;
/** The server's movie as it is written on. had: the draft there was, whose names for the scenes stay (what is being typed in
 *  one keeps its focus). */
export function draftOf(m: Movie, had?: Draft | null): Draft {
  const keys = new Map(had?.scenes.flatMap(s => s.id != null ? [[s.id, s.key] as const] : []));
  return { title: m.title, story: m.story, look: m.look, language: m.language, path: m.path, settings: m.settings, music: m.music, keep: m.keep, longest: m.longest, brief: m.brief, official: m.official, cast: m.cast,
    scenes: m.scenes.map(s => ({ key: keys.get(s.id) ?? `scene-${s.id}`, id: s.id, place: s.place, about: s.about, around: s.around, seconds: s.planned, still: s.still, own: s.own, seed: s.seed, shots: s.shots.map(shotOf) })) };
}

/** As it is sent. Somebody without a name yet is not sent: nothing in the script can be them. */
export const sent = (d: Draft) => ({ ...d, scenes: d.scenes.map(({ key: _k, id, ...x }) => ({ id: id ?? null, ...x })),
  cast: d.cast.map(({ thumb: _t, file: _f, ...x }) => x) });

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
/** One thing both may have changed since base: this page's when it did, else the server's. */
const three = <T,>(base: T, mine: T, theirs: T): T => same(mine, base) ? theirs : mine;

/** What was changed here and what was changed on the server (a scene written by a language model, another tab), both since
 *  base, as one script. The same words changed on both sides: this page's, which somebody is typing. */
export function merged(base: Draft, mine: Draft, theirs: Draft): Draft {
  const out = { ...theirs };
  for (const k of ['title', 'story', 'look', 'language', 'path', 'settings', 'music', 'keep', 'longest', 'official'] as const) Object.assign(out, { [k]: three<unknown>(base[k], mine[k], theirs[k]) });
  out.brief = Object.fromEntries(Object.keys(theirs.brief).map(k => [k, three<unknown>(base.brief[k as keyof Brief], mine.brief[k as keyof Brief], theirs.brief[k as keyof Brief])])) as unknown as Brief;
  out.cast = castOf(base.cast, mine.cast, theirs.cast);
  out.scenes = scenesOf(base.scenes, mine.scenes, theirs.scenes);
  return out;
}
/** By their names: what each side said of somebody, and those new there after those here. */
function castOf(base: Member[], mine: Member[], theirs: Member[]): Member[] {
  const by = (l: Member[], n: string) => l.find(x => x.name === n), known = new Set([...mine, ...base].map(x => x.name));
  return [...mine.flatMap(m => {
    const b = by(base, m.name), t = by(theirs, m.name);
    if (!b) return [m];
    if (!t) return same({ ...m, thumb: 0, file: 0 }, { ...b, thumb: 0, file: 0 }) ? [] : [m];
    return [{ kind: three(b.kind, m.kind, t.kind), name: m.name, also: three(b.also, m.also, t.also), what: three(b.what, m.what, t.what), look: three(b.look, m.look, t.look), voice: three(b.voice, m.voice, t.voice), cut: three(b.cut, m.cut, t.cut),
      ...(same([b.picture, b.box], [m.picture, m.box]) ? { picture: t.picture, box: t.box, thumb: t.thumb, file: t.file } : { picture: m.picture, box: m.box, thumb: m.thumb, file: m.file }) }];
  }), ...theirs.filter(x => !known.has(x.name))];
}
function scenesOf(base: DraftScene[], mine: DraftScene[], theirs: DraftScene[]): DraftScene[] {
  const was = new Map(base.map(s => [s.id, s])), there = new Map(theirs.map(s => [s.id, s]));
  const one = (m: DraftScene): DraftScene[] => {
    const b = m.id != null ? was.get(m.id) : undefined, t = m.id != null ? there.get(m.id) : undefined;
    if (!b) return [m];                                       // made here
    if (!t) return same({ ...m, key: '' }, { ...b, key: '' }) ? [] : [{ ...m, id: undefined }];  // taken out there: stays if it was written on here
    return [{ key: m.key, id: m.id, place: three(b.place, m.place, t.place), about: three(b.about, m.about, t.about), around: three(b.around, m.around, t.around), seconds: three(b.seconds, m.seconds, t.seconds), still: three(b.still, m.still, t.still), own: three(b.own, m.own, t.own), seed: three(b.seed, m.seed, t.seed), shots: three(b.shots, m.shots, t.shots) }];
  };
  const out = mine.flatMap(one), here = new Set(mine.map(s => s.id));
  if (same(mine.map(s => s.id), base.map(s => s.id))) out.sort((a, b) => theirs.findIndex(s => s.id === a.id) - theirs.findIndex(s => s.id === b.id));  // (put in another order there only)
  theirs.forEach((t, i) => {  // new there: after the one it follows
    if (here.has(t.id) || was.has(t.id)) return;
    const before = theirs.slice(0, i).findLast(x => out.some(y => y.id === x.id)), at = before ? out.findIndex(y => y.id === before.id) + 1 : 0;
    out.splice(at, 0, t);
  });
  return out;
}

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

/** The cast, the places or the things with what was taken from pictures (Cut.tsx): one of them as it is now, the others
 *  added as that kind. One left without a name gets one of its own: Person 3, Place 2. */
export function taken(d: Draft, all: { at: number | null; name: string; what: string; box: Member['box']; picture: { id: number; thumb: string | null; file: string } }[], kind: Is = 'person'): Draft {
  let next = d;
  for (const t of all) {
    const look = { picture: t.picture.id, box: t.box, thumb: faceOf(t.picture, t.box), file: t.picture.file };
    const was = t.at != null ? next.cast[t.at] : undefined;
    if (was) {
      const name = t.name || was.name;
      next = { ...renamed(next, was.name, name), cast: next.cast.map((m, i) => i === t.at ? { ...m, ...look, name, what: t.what } : m) };
    } else {
      const one = KINDS[kind].one;
      let n = next.cast.filter(m => m.kind === kind).length + 1;
      while (next.cast.some(m => m.name === `${one} ${n}`)) n++;
      next = { ...next, cast: [...next.cast, newMember({ ...look, kind, name: t.name || `${one} ${n}`, what: t.what || (t.name || kind !== 'person' ? '' : 'person') })] };
    }
  }
  return next;
}
/** How a part of a picture is shown, before the server has said it. */
const faceOf = (p: { id: number; thumb: string | null }, box: Member['box']) => box ? `/api/x/movies/faces/${p.id}?box=${box.join(',')}` : p.thumb;
