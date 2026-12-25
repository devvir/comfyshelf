// Everything read from the server, cached and refreshed by TanStack Query. A change made here refreshes
// whatever shows it (refresh.*), so no view has to remember to redraw another.
import { QueryClient, keepPreviousData, useQuery, type DefaultOptions } from '@tanstack/react-query';
import { client, during, ok } from './client';
import { K, type Key } from './keys';

export { K };
import type { paths } from './schema';
import type { Card, ComfyStatus, ImagesPage } from './types';
import { isVideo } from '../lib/format';
import { session } from '../store/session';
import { live } from '../lib/events';

// reading: every query's read runs with its requests tied to the query's own signal (client.ts: during). A query
// nobody shows any more (the search typed on, another sort or page, a panel closed) or that is asked again while it
// is still being read aborts its request, so only the last one asked is worked out and answered. (The library calls
// this hook a "persister": it is its one place to wrap every query's read.) A read asked for in code, with no view
// showing it (fetchQuery: a step of an action that waits for it), is left alone: it is not a view's to drop.
const reading: NonNullable<DefaultOptions['queries']>['persister'] = (read, context, query) =>
  query.getObserversCount() ? during(context.signal, () => read(context)) : read(context);
export const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 5_000, refetchOnWindowFocus: false, retry: 1, persister: reading } },
});

/** The gallery's query (filters, sort, page), as /api/images takes it; the sidebar and navigator take the same. */
export type ImageQuery = NonNullable<paths['/api/images']['get']['parameters']['query']>;
export type QueueQuery = NonNullable<paths['/api/queue']['get']['parameters']['query']>;
export type TemplateQuery = NonNullable<paths['/api/gen/template']['get']['parameters']['query']>;

export const useFacets = (filters: ImageQuery) =>
  useQuery({ queryKey: [K.facets, filters], queryFn: () => ok(client.GET('/api/facets', { params: { query: filters } })), placeholderData: keepPreviousData });

export const usePromptNav = (filters: ImageQuery, axis: string) =>
  useQuery({ queryKey: [K.nav, filters, axis], queryFn: () => ok(client.GET('/api/prompt-nav', { params: { query: { ...filters, axis } } })),
    placeholderData: keepPreviousData });

/** Which cards a switch of the gallery's (Kept, Queued, Trashed) shows: turned off, they go from the page at once. */
const SWITCHED: Record<string, (c: Card) => boolean> = {
  kept: c => !c.trashed && !c.making, queued: c => !!c.making && c.id < 0, trashed: c => !!c.trashed,
};
const on = (q: Record<string, unknown>, k: string) => k === 'kept' ? q[k] !== '0' : q[k] === '1';
/** The filters a card answers exactly by itself: a column of the image, any of the values picked (app/attributes/
 *  columns.py). A filter not here (ranges, "all of", prompt groups, text search...) is left to the server. */
const PICKED: Record<string, 'text' | 'number'> = { model: 'text', sampler: 'text', scheduler: 'text', steps: 'number', cfg: 'number', seed: 'number' };
/** The orders a page can show by itself, from what its cards carry. */
const ORDERED = new Set(['model', 'sampler', 'scheduler', 'steps', 'cfg', 'seed']);
const list = (v: unknown): string[] => v == null || v === '' ? [] : Array.isArray(v) ? v.map(String) : [String(v)];
const RANGE = /^\s*-?\d*\.?\d+\s*(?:-|\.\.|to)\s*-?\d*\.?\d+\s*$/;  // a number's pick that is a range ("2-8", "5..7.5"), as the server reads it (columns.RANGE)

/** The pages shown from the page before, without waiting for the server (it answers after, and its answer replaces
 *  these): what changed only takes cards away (a switch off, a filter's values narrowed) or reorders them. */
export const localPages = new WeakSet<object>();

/** The page as it was, less the cards that what just changed takes away, or reordered as now asked: what the server
 *  will answer, shown before it does. Anything the page can't tell by itself: the page as it was, until the answer. */
export function narrowed(prev: ImagesPage | undefined, was: Record<string, unknown> | undefined, now: Record<string, unknown>): ImagesPage | undefined {
  if (!prev || !was) return prev;
  // a list that is all on this page is known whole; of a longer one, only which of these cards leave (the cards that
  // come up from its other pages, its order and its count are the server's)
  const whole = prev.total <= prev.items.length && (prev.pages ?? 1) <= 1;
  const keep: ((c: Card) => boolean)[] = [];
  let order = false;
  for (const k of new Set([...Object.keys(was), ...Object.keys(now)])) {
    const a = list(was[k]), b = list(now[k]);
    if (a.join('\u0001') === b.join('\u0001')) continue;
    if (k in SWITCHED) {
      if (!on(was, k) && on(now, k)) return prev;  // turned on: cards to come
      if (on(was, k) && !on(now, k)) keep.push(c => !SWITCHED[k](c));
      continue;
    }
    if (k === 'kind' && a[0] === 'all' && b[0] !== 'all') {  // every type, then one: the other type's files go (a job's card: the server's)
      const videos = b[0] === 'videos';
      keep.push(c => !!c.making || isVideo(c.path) === videos);
      continue;
    }
    if (k in PICKED && b.length && (!a.length || b.every(v => a.includes(v))) && !b.some(v => RANGE.test(v))) {
      const num = PICKED[k] === 'number', want = new Set<string | number>(num ? b.map(Number) : b);
      keep.push(c => { const v = (c as Record<string, unknown>)[k]; return v != null && want.has(num ? Number(v) : String(v)); });
      continue;
    }
    if ((k === 'sort' || k === 'desc') && whole && ORDERED.has(String(now.sort)) && !now.rows) { order = true; continue; }
    return prev;  // widened, or a change the cards can't answer
  }
  if (!keep.length && !order) return prev;
  let items = prev.items.filter(c => keep.every(f => f(c)));
  if (order) {
    const k = String(now.sort), dir = now.desc === false || now.desc === 'false' ? 1 : -1;
    const key = (c: Card) => (c as Record<string, unknown>)[k];
    items = [...items].sort((x, y) => {
      const a = key(x), b = key(y);
      if (a == null || b == null) return a == null ? (b == null ? 0 : 1) : -1;  // no value: last either way
      return dir * (typeof a === 'number' && typeof b === 'number' ? a - b : String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: 'base' }));
    });
  }
  const page = { ...prev, items, total: whole ? Math.max(0, prev.total - (prev.items.length - items.length)) : prev.total };
  localPages.add(page);
  return page;
}
/** last: this list's page as the browser kept it (gallery/last.ts), shown until the first answer comes. */
export const useImages = (params: ImageQuery, enabled: boolean, last?: () => ImagesPage | null) =>
  useQuery({ queryKey: [K.images, params], queryFn: () => ok(client.GET('/api/images', { params: { query: params } })), enabled,
    // shown until the server answers: this very list as it was last shown (last: a gallery tab opened again, the
    // page opened again), else the list before narrowed to what is asked now
    placeholderData: (prev, q) => known(last?.()) ?? (prev ? narrowed(prev, q?.queryKey[1] as Record<string, unknown> | undefined, params as Record<string, unknown>) : undefined) });

/** A page shown before the server answers, as one worked out here (localPages): its cards are usable meanwhile. */
function known(page: ImagesPage | null | undefined): ImagesPage | undefined {
  if (page) localPages.add(page);
  return page ?? undefined;
}

export const useImage = (id: number | null) =>
  useQuery({ queryKey: [K.image, id], queryFn: () => ok(client.GET('/api/images/{iid}', { params: { path: { iid: id! } } })), enabled: id != null,
    placeholderData: keepPreviousData });

export const useFacetValues = (key: string, q: string, unnamed: boolean) =>
  useQuery({ queryKey: [K.facet, key, q, unnamed], queryFn: () => ok(client.GET('/api/facets/{key}', { params: { path: { key }, query: { q, unnamed } } })),
    placeholderData: keepPreviousData });

export const useComfyOptions = (on: boolean) => useQuery({ queryKey: [K.comfyOptions], queryFn: () => ok(client.GET('/api/comfy/options')), enabled: on, staleTime: 60_000 });
export const useAutoPreview = (key: unknown[]) => useQuery({ queryKey: [K.autoPreview, ...key], queryFn: () => ok(client.GET('/api/auto/preview')) });
export const usePrefs = () => useQuery({ queryKey: [K.prefs], queryFn: () => ok(client.GET('/api/prefs')), staleTime: Infinity });
/** A setting's value, by its path (page.section.name: app/prefs.py). */
export function usePref<T = unknown>(key: string): T | undefined {
  return usePrefs().data?.find(p => p.key === key)?.value as T | undefined;
}

/** How often data the server's events keep fresh (lib/events.ts) is read anyway: once a minute while the events come
 * through, in case one was missed; every few seconds while they don't (a proxy holding them back, the stream down). */
export const SAFETY = (): number => (live() ? 60_000 : 3_000);

// ComfyUI and the shelf's jobs: told by events (queue/listeners.ts: a job queued, started, moved on, ended)
const statusQuery = {
  // with several jobs running (a machine with several cards): the one the live preview was turned to (session.previewJob)
  queryKey: [K.status], queryFn: () => ok(client.GET('/api/comfy/status', { params: { query: session().previewJob ? { job: session().previewJob! } : {} } })).catch((e: Error): ComfyStatus => ({
    ok: false, error: String(e.message), url: '', running: 0, pending: 0, running_id: null, running_ids: [], ours: 0, finished_now: 0, failed_24h: 0, task: null, live: null })),
  refetchInterval: SAFETY, staleTime: 0,
};
export const useStatus = () => useQuery(statusQuery);
/** Whether this job is running now, as the status says (a card or a row asks; it is drawn again only when the answer changes). */
export const useIsRunning = (job: string | null | undefined) => useQuery({ ...statusQuery, select: d => !!job && (d.running_ids ?? (d.running_id ? [d.running_id] : [])).includes(job) }).data ?? false;  // (a server from before several engines names one job)
export const useJobs = () => useQuery({
  queryKey: [K.jobs], queryFn: () => ok(client.GET('/api/jobs')), refetchInterval: SAFETY, staleTime: 0,  // scan.changed says when to read it
});

// the running jobs and the page of the list first, alone (light); the queue's sums (time left, duplicates) and the
// finished jobs beside them, each when it comes and read again less often: the tab shows without waiting for them
export const useQueue = (params: QueueQuery, enabled: boolean) => useQuery({
  queryKey: [K.queue, params], queryFn: () => ok(client.GET('/api/queue', { params: { query: { ...params, light: true } } })), enabled, placeholderData: keepPreviousData,
  refetchInterval: SAFETY, staleTime: 0,  // read again when jobs are queued, start, end or are moved (queue/listeners.ts)
});
export const QUEUE_TOTALS = 'queue-totals', QUEUE_FINISHED = 'queue-finished';
export const useQueueTotals = () => useQuery({ queryKey: [QUEUE_TOTALS], queryFn: () => ok(client.GET('/api/queue/totals')), refetchInterval: SAFETY, staleTime: 0 });
export const useQueueFinished = () => useQuery({ queryKey: [QUEUE_FINISHED], queryFn: () => ok(client.GET('/api/queue/finished')), refetchInterval: SAFETY, staleTime: 0 });
/** The queue's sums and finished jobs read again (told by the queue's events, at most every few seconds). */
export const refreshQueueSums = () => { void unhurried(QUEUE_TOTALS as Key); void unhurried(QUEUE_FINISHED as Key); };

export const useModels = () => useQuery({ queryKey: [K.models], queryFn: () => ok(client.GET('/api/models')) });
/** The model folders and the store (the archive or backup folder): reachable, how full, what the store holds, the moves asked for (told by archive.changed). */
export const useArchive = () => useQuery({ queryKey: [K.archive], queryFn: () => ok(client.GET('/api/archive')), refetchInterval: () => SAFETY(), staleTime: 0 });
export const useWorkflows = () => useQuery({ queryKey: [K.workflows], queryFn: () => ok(client.GET('/api/workflows')) });
export const useWorkflowFiles = (enabled: boolean) => useQuery({ queryKey: [K.workflowFiles], queryFn: () => ok(client.GET('/api/workflows/files')), enabled });
// the canvas: the engine's nodes (with the widgets the page makes for each) and its saved workflows
export const useLabels = () => useQuery({ queryKey: [K.labels], queryFn: () => ok(client.GET('/api/labels')), staleTime: 30_000 });
const NODES = { queryKey: [K.canvasNodes], queryFn: () => ok(client.GET('/api/canvas/nodes')), staleTime: 300_000 };
export const useCanvasNodes = () => useQuery(NODES);
/** Every node the engine has, as read in the last minutes. */
export const canvasNodes = () => queryClient.fetchQuery(NODES);
/** Every node, as the engine has them now (one was installed, a model came in). A read already on its way was asked
 * before the change and may not have it: waited for, never taken for this one. */
export async function freshCanvasNodes() {
  if (queryClient.isFetching({ queryKey: NODES.queryKey, exact: true })) await queryClient.fetchQuery({ ...NODES, staleTime: 0 }).catch(() => {});
  return queryClient.fetchQuery({ ...NODES, staleTime: 0, queryFn: () => ok(client.GET('/api/canvas/nodes', { params: { query: { fresh: true } } })) });
}
export const useCanvasWorkflows = (enabled: boolean) => useQuery({ queryKey: [K.canvasWorkflows], queryFn: () => ok(client.GET('/api/canvas/workflows')), enabled, staleTime: 0 });
// the Manager: the engine's release and packs, the builder, catalogues, downloads
// the engine and its build: read again when the build moves on (build.changed, manager/listeners.ts)
export const useEngine = (_building: boolean) => useQuery({ queryKey: [K.engine], queryFn: () => ok(client.GET('/api/manager/engine')), refetchInterval: SAFETY, staleTime: 0 });
export const useBuild = () => useQuery({ queryKey: [K.build], queryFn: () => ok(client.GET('/api/manager/build')),
  refetchInterval: SAFETY, staleTime: 0, retry: false });
export const usePackCatalog = (q: string) => useQuery({ queryKey: [K.packCatalog, q], queryFn: () => ok(client.GET('/api/manager/catalog', { params: { query: { q } } })),
  placeholderData: keepPreviousData, staleTime: 60_000 });
export const useModelCatalog = (q: string, on = true) => useQuery({ queryKey: [K.modelCatalog, q], queryFn: () => ok(client.GET('/api/manager/models', { params: { query: { q } } })), enabled: on,
  placeholderData: keepPreviousData, staleTime: 60_000 });
/** Every model download (the user's own; root's: all), one list wherever downloads show. */
export const useDownloads = (on = true) => useQuery({ queryKey: [K.downloads], enabled: on, queryFn: () => ok(client.GET('/api/manager/downloads')),
  // told by events (downloads/listeners.ts); read now and then in case one was missed, and every few seconds while the
  // events don't come through (a proxy holding them back): a download that ends is seen there too
  refetchInterval: () => SAFETY(), staleTime: 0 });
export const useReleases = (on: boolean) => useQuery({ queryKey: [K.releases], queryFn: () => ok(client.GET('/api/manager/comfyui/releases')), enabled: on, staleTime: 600_000 });
export const usePrompts = () => useQuery({ queryKey: [K.prompts], queryFn: () => ok(client.GET('/api/prompts')) });

export const useGenTemplate = (p: TemplateQuery | null) => useQuery({
  queryKey: [K.genTemplate, p], queryFn: () => ok(client.GET('/api/gen/template', { params: { query: p! } })), enabled: !!p, staleTime: 0, gcTime: 0,
  placeholderData: keepPreviousData,
  // the engine did not answer in time (busy with a long job): asked again, while the window is open, until it does
  refetchInterval: q => q.state.data && !q.state.data.comfy.ok ? ENGINE_RETRY_MS : false,
});
const ENGINE_RETRY_MS = 4000;
export const useEnhanceInfo = (kind: string | null, image: number | null) => useQuery({
  queryKey: [K.enhance, kind, image], queryFn: () => ok(client.GET('/api/enhance/{kind}', { params: { path: { kind: kind! }, query: { image: image! } } })),
  enabled: !!kind && image != null, staleTime: 0, gcTime: 0,
});
export const useTask = (id: string | null) => useQuery({
  queryKey: [K.task, id], queryFn: () => ok(client.GET('/api/comfy/task/{prompt_id}', { params: { path: { prompt_id: id! } } })), enabled: !!id });  // read again on its events (detail/listeners.ts)

/** Read again, letting a read under way finish first (it is shown), then reading once more: what changed during it
 *  is never missed, and a server slower than the changes come is still shown. */
const waiting = new Set<Key>();
function unhurried(k: Key): Promise<void> {
  if (!queryClient.isFetching({ queryKey: [k] })) return queryClient.invalidateQueries({ queryKey: [k] });
  if (waiting.has(k)) return Promise.resolve();
  waiting.add(k);
  return new Promise(done => {
    const look = () => {
      if (queryClient.isFetching({ queryKey: [k] })) return void setTimeout(look, 100);
      waiting.delete(k);
      void queryClient.invalidateQueries({ queryKey: [k] }).then(done);
    };
    setTimeout(look, 100);
  });
}
const inv = (...keys: Key[]) => Promise.all(keys.map(k => queryClient.invalidateQueries({ queryKey: [k] })));
/** What to read again after a change. */
export const refresh = {
  /** names (aliases, categories, notes): everything that shows them, the queue too */
  names: () => inv(K.facets, K.facet, K.nav, K.images, K.image, K.prompts, K.queue, K.models),
  /** new or moved images (a scan, a move, a delete) */
  images: () => inv(K.facets, K.facet, K.nav, K.images, K.image, K.prompts, K.labels),
  /** an image arrived: the gallery's pages now (gallery/listeners.ts)... */
  // (unhurried: asked again every few seconds while a queue runs, a page slower to come than that was dropped for
  // the next each time, and the gallery never showed what had arrived)
  arrived: () => Promise.all([K.images, K.image].map(unhurried)),
  /** ...and what counts and lists images, a little later */
  counts: () => inv(K.facets, K.facet, K.nav, K.prompts, K.labels),
  /** stars or other attributes changed: the counts and lists, not the gallery's pages (gallery/actions.ts's settle) */
  stars: () => inv(K.facets),
  labels: () => inv(K.facets, K.facet, K.nav, K.prompts, K.labels),
  // (a read under way is left to finish: asked again at every job's start and end, a queue slower to answer than the
  // jobs are short would otherwise never be shown, each read dropped for the next)
  queue: () => Promise.all([K.queue, K.status].map(unhurried)),
  prefs: () => inv(K.prefs),
  workflows: () => inv(K.workflows, K.genTemplate),
  /** a workflow saved, renamed or deleted on the canvas (the menus that offer them read them with nothing watching: all) */
  savedWorkflows: () => { void inv(K.canvasWorkflows, K.genTemplate); void queryClient.invalidateQueries({ queryKey: [K.convertCustom], refetchType: 'all' }); },
  models: () => inv(K.models, K.facets, K.images),
};

/** Root in another user's own space: looking and deleting only (the server refuses the rest; menus leave it out). */
export const lookOnly = () => queryClient.getQueryData<{ can_add?: boolean }>(['access'])?.can_add === false;
