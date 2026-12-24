// "Create an image" on the Start page: ComfyShelf's Simple image template (templates/Basics) with your prompt,
// model and size, run on the engine; its progress and its image as it goes.
import { client, ok } from '../../api/client';
import { randomSeed } from '../task/seeds';

export const SIMPLE = 'local:shelf/Basics/simple_image.json';
export const SIZES = { square: [1024, 1024], portrait: [832, 1216], landscape: [1216, 832] } as const;
export type Size = keyof typeof SIZES;
export interface Ask { prompt: string; model: string; size: Size }

type Node = { id: number; type: string; widgets_values?: unknown[] };
type Wf = { nodes: Node[] };

/** The template filled in: model, prompt, size, a new seed. */
export async function simpleWorkflow(a: Ask): Promise<Wf> {
  const r = await fetch(`/api/canvas/template?${new URLSearchParams({ path: SIMPLE })}`);
  if (!r.ok) throw new Error('The Simple image template is missing. Update ComfyShelf to restore it.');
  const wf = await r.json() as Wf;
  const set = (type: string, fn: (v: unknown[]) => unknown[], title?: string) => {
    for (const n of wf.nodes) if (n.type === type && (!title || (n as { title?: string }).title === title)) n.widgets_values = fn(n.widgets_values ?? []);
  };
  set('CheckpointLoaderSimple', () => [a.model]);
  set('CLIPTextEncode', () => [a.prompt], 'Prompt');
  set('EmptyLatentImage', v => [...SIZES[a.size], v[2] ?? 1]);
  set('KSampler', v => [randomSeed(), ...v.slice(1)]);
  return wf;
}

export async function startSimple(wf: Wf): Promise<string> {
  return (await ok(client.POST('/api/canvas/run', { body: { workflow: wf as unknown as Record<string, unknown>, front: true } }))).prompt_id;
}

export const runState = (pid: string) => ok(client.GET('/api/canvas/run/{prompt_id}', { params: { path: { prompt_id: pid } } }));
