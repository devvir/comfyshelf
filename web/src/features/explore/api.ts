import { K } from '../../api/keys';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
// The Explorer's data: the sites and their filters, a page of models, a model, examples, downloads.
import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { toast, toastError } from '../../ui';
import { showWorkflow } from '../canvas/actions';
import { SAFETY, queryClient } from '../../api/queries';
import { useEvent } from '../../lib/events';
import type { components } from '../../api/schema';
import type { GenFill } from '../../store/session';
import { perUser } from '../../store/kept';

export type Card = components['schemas']['ExploreCard'];
export type Model = components['schemas']['ExploreModel'];
export type Version = components['schemas']['ExploreVersion'];
export type ModelFile = components['schemas']['ExploreFile'];
export type Picture = components['schemas']['ExplorePicture'];
export type Download = components['schemas']['ModelDownload'];
export interface Ask { source: string; q: string; type: string; base: string; sort: string; period: string; nsfw: boolean }

export const useOptions = () => useQuery({ queryKey: ['explore-options'], queryFn: () => ok(client.GET('/api/explore/options')), staleTime: 300_000 });

/** Pages of models for what is asked, one after the other (each says where the next is). */
export const useModels = (ask: Ask, on: boolean) => useInfiniteQuery({
  queryKey: ['explore-models', ask], enabled: on, staleTime: 600_000, gcTime: 3_600_000, retry: false,  // kept a while: back from another tab, the same pages
  initialPageParam: '',
  queryFn: ({ pageParam }) => ok(client.GET('/api/explore/models', { params: { query: { ...ask, after: pageParam } } })),
  getNextPageParam: last => last.next || undefined,
});

export const useModel = (source: string | null, id: string | null, nsfw: boolean) => useQuery({
  queryKey: ['explore-model', source, id, nsfw], enabled: !!source && !!id, staleTime: 120_000, retry: false,
  queryFn: () => ok(client.GET('/api/explore/model', { params: { query: { source: source!, id: id!, nsfw } } })),
});

export const useExamples = (source: string, version: string | null, on: boolean, nsfw: boolean) => useQuery({
  queryKey: ['explore-examples', source, version, nsfw], enabled: on && !!version, staleTime: 300_000, retry: false,
  queryFn: () => ok(client.GET('/api/explore/examples', { params: { query: { source, version: version!, nsfw } } })),
});

/** One picture with how it was generated, asked of the site when a list of pictures came without that. */
export const usePicture = (source: string, p: Picture, nsfw: boolean) => useQuery({
  queryKey: ['explore-picture', source, p.id, nsfw], enabled: !p.meta && !!p.more && !!p.id, staleTime: 3_600_000, retry: false,
  queryFn: () => ok(client.GET('/api/explore/picture/details', { params: { query: { source, id: p.id!, nsfw } } })),
});

/** The NSFW switch, kept in this browser (shown only where the setting allows adult content). */
const NSFW = 'comfyshelf-explore-nsfw';
export const savedNsfw = () => { try { return localStorage.getItem(NSFW) === '1'; } catch { return false; } };
export const saveNsfw = (on: boolean) => { try { localStorage.setItem(NSFW, on ? '1' : '0'); } catch { /* private mode: for this visit only */ } };

export { useDownloads } from '../../api/queries';  // one list of downloads, the top bar's (downloads/DownloadsButton.tsx)

/** Identifying the models here (root): how far it is, read again when it moves on (identify.changed). */
export function useIdentify(source: string, on: boolean) {
  useEvent('identify.changed', () => { if (on) void queryClient.invalidateQueries({ queryKey: ['explore-identify', source] }); });
  return useQuery({
    queryKey: ['explore-identify', source], enabled: on, queryFn: () => ok(client.GET('/api/explore/identify', { params: { query: { source } } })),
    refetchInterval: q => q.state.data?.running ? SAFETY() : false,
  });
}
export async function identify(source: string) {
  queryClient.setQueryData(['explore-identify', source], await ok(client.POST('/api/explore/identify', { params: { query: { source } } })));
  // a few files are done before this answer is here: it still says running, and the event that it ended has passed
  void queryClient.invalidateQueries({ queryKey: ['explore-identify', source] });
}

export async function download(f: ModelFile, folder: string) {
  await ok(client.POST('/api/explore/downloads', { body: { url: f.url, folder, filename: f.name } }));
  await queryClient.invalidateQueries({ queryKey: [K.downloads] });
}

export const size = (n: number) => !n ? '' : n >= 2 ** 30 ? `${(n / 2 ** 30).toFixed(1)} GB` : n >= 2 ** 20 ? `${Math.round(n / 2 ** 20)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
export const count = (n: number) => n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${(n / 1e3).toFixed(n >= 1e4 ? 0 : 1)}k` : String(n);

// the samplers as the sites' pictures name them (the A1111 names), in ComfyUI's words: [sampler, scheduler]
const SAMPLERS: Record<string, [string, string?]> = {
  'euler a': ['euler_ancestral'], 'euler': ['euler'], 'heun': ['heun'], 'lms': ['lms'], 'ddim': ['ddim'], 'uni_pc': ['uni_pc'], 'unipc': ['uni_pc'], 'lcm': ['lcm'],
  'dpm++ 2m': ['dpmpp_2m'], 'dpm++ 2m karras': ['dpmpp_2m', 'karras'], 'dpm++ 2m sde': ['dpmpp_2m_sde'], 'dpm++ 2m sde karras': ['dpmpp_2m_sde', 'karras'],
  'dpm++ sde': ['dpmpp_sde'], 'dpm++ sde karras': ['dpmpp_sde', 'karras'], 'dpm++ 2s a': ['dpmpp_2s_ancestral'], 'dpm++ 2s a karras': ['dpmpp_2s_ancestral', 'karras'],
  'dpm++ 3m sde': ['dpmpp_3m_sde'], 'dpm++ 3m sde karras': ['dpmpp_3m_sde', 'karras'], 'dpm2': ['dpm_2'], 'dpm2 a': ['dpm_2_ancestral'],
};

// the schedules as A1111 names them ("Schedule type"), in ComfyUI's words; Automatic is the sampler's own
const SCHEDULES: Record<string, string> = { karras: 'karras', exponential: 'exponential', 'sgm uniform': 'sgm_uniform', simple: 'simple', normal: 'normal',
  'ddim': 'ddim_uniform', beta: 'beta', uniform: 'normal', 'align your steps': 'normal', 'kl optimal': 'kl_optimal', 'linear quadratic': 'linear_quadratic' };

/** A picture's making, as a new task takes it. */
export function fillFrom(meta: NonNullable<Picture['meta']>): GenFill {
  const settings: Record<string, string | number> = {};
  const name = String(meta.sampler || '').trim().toLowerCase(), known = SAMPLERS[name];
  if (known) { settings.sampler = known[0]; if (known[1]) settings.scheduler = known[1]; }
  else if (name) settings.sampler = name.replace(/ /g, '_');  // ComfyUI's own name, as some pictures have it
  const plan = String(meta.scheduler || '').trim().toLowerCase(), schedule = SCHEDULES[plan] ?? (plan && plan !== 'automatic' ? plan.replace(/ /g, '_') : '');
  if (schedule) settings.scheduler = schedule;  // said apart from the sampler: it wins over the one in the sampler's name
  if (typeof meta.steps === 'number') settings.steps = meta.steps;
  if (typeof meta.cfg === 'number') settings.cfg = meta.cfg;
  const wh = /^(\d+)\s*x\s*(\d+)$/.exec(String(meta.size || ''));
  return { positive: meta.prompt || '', negative: meta.negative || undefined, settings, size: wh ? [Number(wh[1]), Number(wh[2])] : undefined,
    seed: typeof meta.seed === 'number' ? meta.seed : undefined, model: meta.model || undefined };
}

/** A picture's workflow on the canvas: the whole one where the site or the picture's file kept it, else a plain
 *  text-to-image one from the prompt and settings, with the model (true: opened). */
export async function openInCanvas(p: Picture, v: Version): Promise<boolean> {
  const meta = p.meta, f = meta?.prompt ? fillFrom(meta) : null;
  const file = v.files.find(x => x.primary) ?? v.files[0], named = meta?.model ? `${meta.model}.safetensors` : undefined;
  const kind = file?.folder.split('/')[0];  // loras/SDXL: a LoRA, in its family's folder
  const fill = f && {
    positive: f.positive, negative: f.negative ?? '', seed: f.seed, width: f.size?.[0], height: f.size?.[1],
    sampler: f.settings?.sampler as string | undefined, scheduler: f.settings?.scheduler as string | undefined,
    steps: f.settings?.steps as number | undefined, cfg: f.settings?.cfg as number | undefined,
    checkpoint: kind === 'checkpoints' ? file.name : named, lora: kind === 'loras' ? file.name : undefined };
  try {
    const r = await ok(client.POST('/api/explore/canvas', { body: { url: p.url, workflow: meta?.workflow ?? null, fill } }));
    showWorkflow(r.workflow);
    if (!r.full) toast('The site shared only the prompt and settings. ComfyShelf built a basic text-to-image workflow from the prompt and settings.');
    return true;
  } catch (e) { toastError(e); return false; }
}

/** What Explore shows, kept while the app is open: going to another tab and back finds the same search, filters
 * and open model. The search and filters are kept across visits too. */
export const useExploreState = create<{ ask: Ask; typed: string; open: Card | null; set: (p: Partial<{ ask: Ask; typed: string; open: Card | null }>) => void }>()(
  persist(set => ({ ask: { source: '', q: '', type: '', base: '', sort: '', period: '', nsfw: savedNsfw() }, typed: '', open: null, set: p => set(p) }),
    { name: 'comfyshelf-explore', partialize: ({ ask, typed }) => ({ ask, typed }) }));
perUser(useExploreState, 'comfyshelf-explore');  // each user's own on a shared browser
