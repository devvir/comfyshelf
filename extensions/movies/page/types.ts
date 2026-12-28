// A movie as the server says it (server/routes.py).
import type { Box } from 'comfyshelf';

import type { Is } from './kinds';

/** kind: somebody of the cast, a place or a thing (the server says it for a movie written before they were told apart). */
export interface Member { kind: Is; name: string; also: string[]; what: string; look: string; voice: string; picture: number | null;
  /** Cut out of the picture, so what is behind them there is not used. '': yes, but for a place. */
  cut: string;
  /** The part of the picture that is them: left, top, width, height, as shares of it. None: all of it. */
  box: Box | null;
  /** How they look (that part), and the whole picture: the server says them. */
  thumb?: string | null; file?: string | null }
/** seconds: typed (fixed) or the language model's; none: worked out. lasts: what it is made with. */
export interface Shot { text: string; seconds: number | null; fixed: boolean; lasts?: number;
  /** How it is filmed: one of the lists' (Choices), words of one's own, or nothing. sound: what is heard besides the voices. */
  size?: string; angle?: string; move?: string; into?: string; sound?: string }
/** artifact: a part of the finished movie, no longer in the gallery (its id is the artifact's). */
export interface Video { id: number; thumb: string; file: string; artifact: boolean }
export type State = 'adding' | 'waiting' | 'running' | 'done' | 'failed' | 'none';
export interface Scene {
  id: number; place: string; shots: Shot[]; seconds: number;
  about: string; around: string /* who and what else is there */; planned: number | null;           // what happens in it, and how long it is to be
  still: number | null; still_thumb: string | null;  // the picture it starts from
  told: string;                 // what the video model reads
  who: string[];                // who of the cast is in it
  problem: string | null; advice: string | null; state: State; stale: boolean; error: string | null; job: string | null; own: string | null /* told in words of its own */; seed: number; video: Video | null; old: boolean /* the video it had before, while another is made */;
}
/** What its maker says of the movie. "custom": the words beside it, in place of one from the list. */
export interface Brief {
  kind: string; kind_text: string; style: string; style_text: string; tone: string; seconds: number | null; pace: string; pace_text: string;
  freedom: string; speech: string; shape: string; shape_text: string; help: string; rules: string | null /* said in every scene; null: the usual (Choices.rules) */;
  texts: Record<string, Record<string, string>> /* what it says otherwise of the texts every movie has */; scenes: string /* once it is finished: '' a part of it only, 'gallery' there too */; movie_tags: string[]; scene_tags: string[];
  templates: Partial<Record<From, string>> /* in place of the model's own */;
}
/** Something a language model is doing for it (server/writer.py). */
export type What = 'movie' | 'plan' | 'shots' | 'scene' | 'change' | 'review' | 'idea';
export interface Ask { id: number; what: What; scene: number | null }
export interface Finding { scene: number | null; wrong: string; fix: string }
export interface Movie {
  id: number; rev: number; title: string; story: string; look: string; language: string; path: string; settings: Record<string, unknown>; music: boolean; keep: boolean; longest: number;
  brief: Brief; official: boolean; every: string /* what its type and look say in every scene */; maker: string; cuts: boolean /* somebody is cut out of their picture */; uses: string[] /* the templates its scenes are made with */;
  cast: Member[]; scenes: Scene[]; video: Video | null; error: string | null; note: string | null; unknown: { id: number; thumb: string; file: string }[] /* pictures nobody has said who is in */; asks: Ask[]; review: Finding[] | null; back: string | null /* what going back undoes */;
  to_make: number; joining: boolean;
}
/** What a scene starts from: the pictures of who is in it, words, or its first picture. */
export type From = 'refs' | 'words' | 'still';
export interface SceneTemplate { path: string; title: string; mine: boolean; settings: string[] }
/** What a new movie starts with. */
export interface Defaults { look: string; language: string; path: string; settings: Record<string, unknown>; music: boolean; keep: boolean; longest: number; official: boolean; brief: Brief }
/** What was asked of a language model, and one of them whole. */
export interface Asked { id: number; what: What; scene: number | null; model: string; wish: string; at: number; state: 'waiting' | 'done' | 'failed'; error: string | null }
export interface AskedWhole { id: number; instructions: string; text: string; answer: string; error: string | null }
export interface Version { id: number; at: number; why: string; scenes: number }
/** What there is to choose from (server: kinds/, styles/, makers/, camera.py). */
export interface Guide { id: string; label: string; group: string; words: string }
export interface Term { id: string; label: string; tip: string }
export type Filmed = 'size' | 'angle' | 'move' | 'into';
export interface Way { path: string; label: string; refs: string | null; words: string | null; still: string | null }
export interface Maker { id: string; label: string; tip: string; least: number; best: number; most: number; shots: number | null; speaks: boolean; official: boolean; ways: Way[] }
export interface Choices { rules: string; kinds: Guide[]; styles: Guide[]; camera: Record<Filmed, Term[]>; makers: Maker[] }
export interface Listed { id: number; title: string; scenes: number; done: number; changed_at: number; thumb: string | null; video: number | null }
/** A language model that can write the scenes. */
/** cloud: a service on the internet. It writes only when it is chosen. */
export interface Writer { file: string; label: string; url: string; folder: string; here: boolean; slow: boolean; size?: number; cloud?: boolean }
