import { kindOf } from './kinds';
// How numbers, times and names are shown.

/** A setting's value: whole numbers as they are, others to 3 decimals; nothing: NA. */
export const num = (v: unknown) => v == null ? 'NA' : typeof v === 'number' && !Number.isInteger(v) ? String(+v.toFixed(3)) : String(v);

/** A duration, roughly: 40 s, 12 min, 1 h 05. */
export const dur = (s: number | null | undefined) => s == null ? '?' : s < 60 ? `${Math.round(s)} s` : s < 3600 ? `${Math.round(s / 60)} min`
  : `${Math.floor(s / 3600)} h ${String(Math.round(s % 3600 / 60)).padStart(2, '0')}`;

/** A duration as a clock: 40 s, 3:05, 1:02:05. */
export const clockDur = (secs: number | null | undefined) => {
  if (secs == null) return '';
  const s = Math.round(secs);  // whole seconds first: 59.6 is 1:00, never 0:60
  return s < 60 ? `${s} s` : s < 3600 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
    : `${Math.floor(s / 3600)}:${String(Math.floor(s % 3600 / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
};

/** A moment: its time today, else its weekday and time. */
export function at(t: number) {
  const d = new Date(t * 1000), now = new Date();
  const hm = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === now.toDateString() ? hm : `${d.toLocaleDateString([], { weekday: 'short' })} ${hm}`;
}

/** Sampler speed: seconds per step, or steps per second when faster. */
/** A date and time in the browser's language and zone (seconds since 1970). */
export const day = (t: number) => new Date(t * 1000).toLocaleDateString(undefined, { dateStyle: 'medium' });
export const dateTime = (t: number) => new Date(t * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
export const speed = (sps?: number) => !sps ? '' : sps >= 1 ? `${sps.toFixed(1)} s/it` : `${(1 / sps).toFixed(1)} it/s`;

export const stars = (n: number | null | undefined) => n ? '★'.repeat(n) : '';

/** A count as it is read at a glance, for numbers that grow: 624, 2.5K, 85K, 1.2M. exact: the whole number, for a
 *  title, when it was shortened. */
const COMPACT = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 });
export const count = (n: number | null | undefined) => n == null ? '' : COMPACT.format(n);
export const exact = (n: number | null | undefined) => n != null && Math.abs(n) >= 1000 ? n.toLocaleString() : undefined;
/** A word as a count calls it: "job" for 1, "jobs" for any other (0 too). plural: with the count, "3 jobs". */
export const counted = (n: number, word: string, many = word + 's') => n === 1 ? word : many;
export const plural = (n: number, word: string, many = word + 's') => `${n} ${counted(n, word, many)}`;

/** "category/name" -> ["category/", "name"]; no category: ["", alias]. */
export function aliasParts(a: string | null | undefined): [string, string] {
  const s = a || '', i = s.indexOf('/');
  return i < 0 ? ['', s] : [s.slice(0, i + 1), s.slice(i + 1)];
}

/** A file's name without its folders. */
export const baseName = (f: string) => f.replace(/^.*[\\/]/, '');
/** What a file is, by its name: one list for each (the server's are app/media.py's). */
export const MODEL_FILE = /\.(safetensors|sft|ckpt|pt|pth|gguf|bin|onnx)$/i;
export const VIDEO_FILE = /\.(mp4|webm|mov|mkv)$/i;
export const AUDIO_FILE = /\.(flac|mp3|wav|ogg|opus|m4a)$/i;
/** A model or LoRA file as names show it: no folder, no extension. */
export const shortName = (f: string) => baseName(f).replace(MODEL_FILE, '');

/** Natural A-Z: case ignored, numbers as numbers. */
export const natural = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });

/** A prompt hash as shown and copied: its first 8 characters, with #. Every filter takes this form. */
export const shortHash = (h: string | null | undefined) => h ? '#' + h.slice(0, 8) : '';

/** An image's lighter picture (about 1600 px, a fraction of the file) from its file's address: for a phone. */
export const light = (file: string) => file.replace(/^\/file\//, '/preview/');
/** A size in short form: 2.1 GB, 340 MB, 12 KB. */
export const bytes = (n: number | null | undefined) => n == null ? '' : n >= 1e12 ? `${(n / 1e12).toFixed(1)} TB` : n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n >= 1e6 ? `${Math.round(n / 1e6)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`;
export { isPicture, kindOf } from './kinds';
/** A video, by its file's name: shown playing where an image is shown still. */
export const isVideo = (path: string | null | undefined) => !!path && VIDEO_FILE.test(path);
/** What gallery files are called in a sentence, by what they are: "image", "video", or "file" for some of each. */
export const noun = (files: { path?: string | null }[]) => {
  const ones = new Set(files.map(f => kindOf(f.path).one));
  return ones.size === 1 ? [...ones][0] : !ones.size ? 'image' : 'file';
};
/** Gallery files counted by what they are: "1 image", "3 videos", "5 files". n: a count other than the list's (a
 *  server's answer for them). */
export const things = (files: { path?: string | null }[], n = files.length) => plural(n, noun(files));
