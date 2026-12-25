// A video's length, for a template with two ways to it: in one go, or in parts by another template. The rules: which
// way a number of seconds takes, how many parts it needs, and what each part's prompt starts as.
import type { GenTemplate } from '../../api/types';
import type { Form } from './form';

type Length = NonNullable<GenTemplate['length']>;
type Parts = Length['in_parts'];
export type Way = Length['way'];

export const secondsOf = (p: Parts, n: number) => (p.first + (n - 1) * p.step) / p.fps;
/** The fewest parts that make at least this many seconds. (A hair less counts: 14.6 s shown is 14.56 s made.) */
export const partsFor = (p: Parts, seconds: number) => Math.min(p.max, Math.max(p.min, Math.ceil((seconds * p.fps - p.first) / p.step - 0.05) + 1));

/** The way these seconds are made: the one picked by hand, else in one go for as long as that is good for. */
export const wayFor = (l: Length, seconds: number, picked: Way | null): Way => picked ?? (seconds > l.most ? 'parts' : 'one_go');

/** The template for it: the parts one says how many. */
export const workflowFor = (l: Length, way: Way, seconds: number) => way === 'one_go' ? l.one_go : `${l.parts}?parts=${partsFor(l.in_parts, seconds)}`;

const MARK = /^[ \t]*#(\d+)\b[ \t:.)-]*/m;
/** A prompt for a video in parts written as one text ("#1 ...", "#2 ..."): one with no parts is every part's, and
 * parts missing at the end go on as the last one. What is written is never cut. */
export function inParts(text: string, n: number): string {
  const told = text.split(/^(?=[ \t]*#\d+\b)/m).filter(x => x.trim());
  const marked = MARK.test(text), last = (marked ? told[told.length - 1].replace(MARK, '') : text).trim();
  const have = marked ? told.length : 0;
  return [...(have ? [text.trimEnd()] : []), ...Array.from({ length: Math.max(0, n - have) }, (_, i) => `#${have + i + 1} ${last}`)].join('\n\n');
}
/** Back to one go: the first part's words. */
export function firstPart(text: string): string {
  if (!MARK.test(text)) return text;
  return text.split(/^(?=[ \t]*#\d+\b)/m).filter(x => x.trim())[0].replace(MARK, '').trim();
}

/** The form of a video that went from one way to the other, or to another number of parts: its words go along. A part
 * nobody wrote says what the video says (the template's own example is about somebody else's picture). touched: the
 * parts filled in here are the task's own, so they are sent. */
export function lengthened(t: GenTemplate, f: Form, touched: Set<string>, filled: Set<string>): Form {
  if (!t.length) return f;
  const p = f.prompt.positive, out = { ...f, settings: { ...f.settings } };
  const say = (v: string) => { out.prompt = { ...f.prompt, positive: v, g: v, l: v }; };
  if (t.length.way === 'one_go') say(firstPart(p));
  else if (t.parts?.written) say(inParts(p, t.parts.value));
  else for (const x of t.settings) {
    if (x.type !== 'text' || x.role !== 'positive' || touched.has('set:' + x.key) && !filled.has(x.prompt!)) continue;
    out.settings[x.key] = p; touched.add('set:' + x.key); filled.add(x.prompt!);
  }
  return out;
}
