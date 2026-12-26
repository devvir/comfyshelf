// A film's script as its window has it: what is asked of the server, and what saving it would make again.
import type { Film } from '../../api/types';

export interface SceneDraft { key: string; id?: number; prompt: string; seconds: number; seed?: number; again?: boolean }
export interface Script { path: string; title: string; pictures: { id: number; thumb: string | null }[]; common: string; music: boolean; keep: boolean; scenes: SceneDraft[] }

let made = 0;
export const sceneOf = (prompt = '', seconds = 5): SceneDraft => ({ key: `new-${++made}-${Date.now()}`, prompt, seconds });

export const scriptOf = (f: Film): Script => ({ path: f.path, title: f.title, pictures: f.pictures.map(p => ({ id: p.id, thumb: p.thumb ?? null })), common: f.common, music: f.music, keep: f.keep,
  scenes: f.scenes.map(s => ({ key: `scene-${s.id}`, id: s.id, prompt: s.prompt, seconds: s.seconds, seed: s.seed })) });

/** A story answered as numbered scenes ("#1 ...", "#2 ..."), as their prompts. */
export function split(text: string): string[] {
  const parts = text.split(/^[ \t]*#\d+\b[ \t:.)-]*/m).map(x => x.trim());
  return parts.slice(1).filter(Boolean);
}

/** What holds for every scene changed: all of them are made again. */
export const whole = (now: Script, settings: Record<string, unknown>, film: Film) => now.path !== film.path || now.common.trim() !== film.common || now.music !== film.music
  || now.pictures.map(p => p.id).join() !== film.pictures.map(p => p.id).join() || JSON.stringify(Object.entries(settings).sort()) !== JSON.stringify(Object.entries(film.settings).sort());

/** How many scenes saving would make: all of them when what holds for every scene changed, else the new ones, those
 * changed or asked for again, and those with no video and none on its way. (The server has the last word: a scene that
 * names no picture that moved keeps its video.) */
export function toMake(now: Script, settings: Record<string, unknown>, film: Film | undefined): number {
  if (!film) return now.scenes.length;
  if (whole(now, settings, film)) return now.scenes.length;
  return now.scenes.filter(s => {
    const was = film.scenes.find(x => x.id === s.id);
    return !was || s.again || s.prompt.trim() !== was.prompt || s.seconds !== was.seconds || was.state === 'failed' || was.state === 'none';
  }).length;
}

/** Whether the scenes, or their order, are others than the film was joined from. */
export const reordered = (now: Script, film: Film) => now.scenes.map(s => s.id).join() !== film.scenes.map(s => s.id).join();
