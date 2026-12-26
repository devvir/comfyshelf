// A movie as the server says it (server/routes.py).
export interface Member { name: string; also: string[]; what: string; look: string; voice: string; picture: number | null; thumb?: string | null }
/** seconds: typed (fixed) or the language model's; none: worked out. lasts: what it is made with. */
export interface Shot { text: string; seconds: number | null; fixed: boolean; lasts?: number }
export interface Video { id: number; thumb: string; file: string }
export type State = 'adding' | 'waiting' | 'running' | 'done' | 'failed' | 'none';
export interface Scene {
  id: number; place: string; shots: Shot[]; seconds: number;
  told: string;                 // what the video model reads
  who: string[];                // who of the cast is in it
  problem: string | null; state: State; stale: boolean; error: string | null; job: string | null; video: Video | null;
}
export interface Movie {
  id: number; rev: number; title: string; story: string; look: string; language: string; path: string; settings: Record<string, unknown>; music: boolean; keep: boolean;
  cast: Member[]; scenes: Scene[]; video: Video | null; error: string | null; note: string | null; writing: { scene: number | null } | null; to_make: number; joining: boolean;
}
export interface Listed { id: number; title: string; scenes: number; done: number; changed_at: number; thumb: string | null; video: number | null }
/** A language model that can write the scenes. */
export interface Writer { file: string; label: string; url: string; folder: string; here: boolean }
