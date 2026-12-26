/** The project as the editor's API sends it (its codec's plain form), and small readings of it. */

export type Fraction = string; // "num/den"

export interface SourceFacts {
  kind: 'video' | 'audio' | 'image';
  duration: Fraction | null;
  rate: Fraction | null;
  width: number;
  height: number;
  has_audio: boolean;
}

export interface Effect {
  id: string;
  kind: string;
  params: Record<string, number | boolean | string>;
}

export interface Clip {
  id: string;
  media: string;
  facts: SourceFacts;
  start: number;
  length: number;
  source_in: Fraction;
  speed: Fraction;
  reversed: boolean;
  silent?: boolean;  // its own sound is off
  effects: Effect[];
}

export interface Transition {
  id: string;
  left: string;
  right: string;
  length: number;
  kind: string;
}

export interface Track {
  id: string;
  kind: 'video' | 'audio';
  clips: Clip[];
  transitions: Transition[];
  muted: boolean;
  hidden: boolean;
}

export interface Project {
  id: string;
  name: string;
  width: number;
  height: number;
  rate: Fraction;
  tracks: Track[];
  sample_rate: number;
}

export interface DocView {
  project: Project;
  revision: number;
  duration: number;
  undo: string | null;
  redo: string | null;
  look: string;  // changes when what the project draws changes without an edit (a clip measured for Stabilise)
}

export interface Param {
  name: string;
  type: 'number' | 'bool' | 'choice' | 'media' | 'text' | 'color';
  label: string;
  tip: string;
  default: number | boolean | string;
  min: number | null;
  max: number | null;
  step: number | null;
  choices: string[];
  accepts: string;  // a media setting: the kind of file it takes ("look")
  when: string;     // a switch this setting only matters with on: shown only then
}

export interface EffectKind {
  name: string;
  label: string;
  tip: string;
  applies_to: 'video' | 'audio' | 'any';
  params: Param[];
}

export interface Capabilities {
  edits: string[];
  effects: EffectKind[];
  transitions: { name: string; label: string; tip: string }[];
  preview: { section_seconds: number };
}

export interface Job {
  id: string;
  kind: 'export' | 'shots' | 'prepare';
  project: string;
  label: string;
  state: 'waiting' | 'running' | 'done' | 'failed' | 'cancelled';
  progress: number;
  result: unknown;
  error: string | null;
}

export interface ProjectSummary {
  id: string;
  name: string;
  duration: number;
  rate: Fraction;
  revision: number;
}

export function num(f: Fraction | null | undefined): number {
  if (!f) return 0;
  const [n, d] = f.split('/');
  return Number(n) / Number(d ?? 1);
}

export function duration(p: Project): number {
  return Math.max(0, ...p.tracks.flatMap((t) => t.clips.map((c) => c.start + c.length)));
}

/** "1:02.15": minutes, seconds and frames. */
export function timecode(frame: number, rate: number): string {
  const fps = Math.round(rate);
  const whole = Math.floor(frame / rate);
  const f = Math.max(0, Math.round(frame - whole * rate)) % Math.max(1, fps);
  const m = Math.floor(whole / 60);
  const s = whole % 60;
  return `${m}:${String(s).padStart(2, '0')}.${String(f).padStart(2, '0')}`;
}

/** The frame a typed time is: "5" (seconds), "1:05", "1:00:05", each with frames after a dot. None when it is no time. */
export function frameOf(text: string, rate: number): number | null {
  const m = /^\s*(?:(?:(\d+):)?(\d+):)?(\d+)(?:[.,](\d+))?\s*$/.exec(text);
  return m ? Math.ceil((Number(m[1] ?? 0) * 3600 + Number(m[2] ?? 0) * 60 + Number(m[3])) * rate - 1e-6) + Number(m[4] ?? 0) : null;
}

/** A plain colour as media: "color:#rrggbbaa". solid: how much of what is under it is hidden, 0 to 1. */
export function colourOf(media: string): { colour: string; solid: number } | null {
  const m = /^color:(#[0-9a-f]{6})([0-9a-f]{2})?$/.exec(media);
  return m ? { colour: m[1], solid: m[2] ? parseInt(m[2], 16) / 255 : 1 } : null;
}
export const colour = (c: string, solid: number) => `color:${c}${Math.round(solid * 255).toString(16).padStart(2, '0')}`;

export function findClip(p: Project, id: string): { track: Track; clip: Clip } | null {
  for (const track of p.tracks) {
    const clip = track.clips.find((c) => c.id === id);
    if (clip) return { track, clip };
  }
  return null;
}

export function findTransition(p: Project, id: string): { track: Track; transition: Transition } | null {
  for (const track of p.tracks) {
    const transition = track.transitions.find((t) => t.id === id);
    if (transition) return { track, transition };
  }
  return null;
}

/** The moment of the source a clip shows at one of its own frames (seconds). */
export function sourceAt(c: Clip, offset: number, rate: number): number {
  const step = num(c.speed) / rate;
  const span = c.length * step;
  const start = num(c.source_in);
  return c.reversed ? start + span - offset * step : start + offset * step;
}

/** Two clips that touch, the first ending where the second starts, with no transition yet. */
export function joinable(t: Track, left: string, right: string): boolean {
  const a = t.clips.find((c) => c.id === left);
  const b = t.clips.find((c) => c.id === right);
  return !!a && !!b && b.start === a.start + a.length && !t.transitions.some((x) => x.left === left && x.right === right);
}

export function mediaName(media: string): string {
  const rest = media.includes(':') ? media.slice(media.indexOf(':') + 1) : media;
  return rest.split('/').pop() || media;
}

/** A number as the exact fraction the editor keeps: 1.5 is "3/2", 0.333 is "333/1000". */
export function fraction(x: number): Fraction {
  for (let d = 1; d <= 1000; d++) {
    const n = Math.round(x * d);
    if (Math.abs(n / d - x) < 1e-9) return `${n}/${d}`;
  }
  return `${Math.round(x * 1000)}/1000`;
}
