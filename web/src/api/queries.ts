// Everything read from the server, cached and refreshed by TanStack Query. A change made here refreshes
// whatever shows it (refresh.*), so no view has to remember to redraw another.
import { QueryClient, keepPreviousData, useQuery } from '@tanstack/react-query';
import { get, query } from './client';
import type {
  AutoPreview, ComfyOptions, ComfyStatus, EnhanceInfo, Facet, Facets, GenTemplate, ImageDetail, ImagesPage, JobState, Models, NavPrompt, Pref,
  PromptItem, PromptRow, QueueData, WorkflowFile, WorkflowsOverview } from './types';

export const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 5_000, refetchOnWindowFocus: false, retry: 1 } },
});

type Params = Record<string, unknown>;

export const useFacets = (filters: Params) =>
  useQuery({ queryKey: ['facets', filters], queryFn: () => get<Facets>('/api/facets?' + query(filters)), placeholderData: keepPreviousData });

export const usePromptNav = (filters: Params, axis: string) =>
  useQuery({ queryKey: ['nav', filters, axis], queryFn: () => get<NavPrompt[]>('/api/prompt-nav?' + query({ ...filters, axis })), placeholderData: keepPreviousData });

export const useImages = (params: Params, enabled: boolean) =>
  useQuery({ queryKey: ['images', params], queryFn: () => get<ImagesPage>('/api/images?' + query(params)), placeholderData: keepPreviousData, enabled });

export const useImage = (id: number | null) =>
  useQuery({ queryKey: ['image', id], queryFn: () => get<ImageDetail>(`/api/images/${id}`), enabled: id != null, placeholderData: keepPreviousData });

export const useFacetValues = (key: string, q: string, unnamed: boolean) =>
  useQuery({ queryKey: ['facet', key, q, unnamed], queryFn: () => get<Facet<PromptItem>>(`/api/facets/${key}?` + query({ q, unnamed: unnamed || '' })),
    placeholderData: keepPreviousData });

export const useComfyOptions = (on: boolean) => useQuery({ queryKey: ['comfy-options'], queryFn: () => get<ComfyOptions>('/api/comfy/options'), enabled: on, staleTime: 60_000 });
export const useAutoPreview = (key: unknown[]) => useQuery({ queryKey: ['auto-preview', ...key], queryFn: () => get<AutoPreview>('/api/auto/preview') });
export const usePrefs = () => useQuery({ queryKey: ['prefs'], queryFn: () => get<Pref[]>('/api/prefs'), staleTime: Infinity });
/** The settings' values: P.key. */
export function usePref<T = any>(key: string): T | undefined {
  return usePrefs().data?.find(p => p.key === key)?.value;
}

// ComfyUI and the shelf's jobs: polled, faster while something runs
export const useStatus = () => useQuery({
  queryKey: ['status'], queryFn: () => get<ComfyStatus>('/api/comfy/status').catch(e => ({ ok: false, error: String(e.message) }) as ComfyStatus),
  refetchInterval: q => q.state.data && q.state.data.running + q.state.data.pending ? 1000 : 6000, staleTime: 0,
});
export const useJobs = () => useQuery({
  queryKey: ['jobs'], queryFn: () => get<JobState>('/api/jobs'), refetchInterval: q => q.state.data?.running ? 700 : 3000, staleTime: 0,
});

export const useQueue = (params: Params, enabled: boolean) => useQuery({
  queryKey: ['queue', params], queryFn: () => get<QueueData>('/api/queue?' + query(params)), enabled, placeholderData: keepPreviousData,
  refetchInterval: q => q.state.data && (q.state.data.running || q.state.data.pending.length) ? 2000 : 6000, staleTime: 0,
});

export const useModels = () => useQuery({ queryKey: ['models'], queryFn: () => get<Models>('/api/models') });
export const useWorkflows = () => useQuery({ queryKey: ['workflows'], queryFn: () => get<WorkflowsOverview>('/api/workflows') });
export const useWorkflowFiles = (enabled: boolean) => useQuery({ queryKey: ['workflow-files'], queryFn: () => get<WorkflowFile[]>('/api/workflows/files'), enabled });
export const usePrompts = () => useQuery({ queryKey: ['prompts'], queryFn: () => get<PromptRow[]>('/api/prompts') });

export const useGenTemplate = (p: Params | null) => useQuery({
  queryKey: ['gen-template', p], queryFn: () => get<GenTemplate>('/api/gen/template?' + query(p!)), enabled: !!p, staleTime: 0, gcTime: 0,
  placeholderData: keepPreviousData,
});
export const useEnhanceInfo = (kind: string | null, image: number | null) => useQuery({
  queryKey: ['enhance', kind, image], queryFn: () => get<EnhanceInfo>(`/api/enhance/${kind}?image=${image}`), enabled: !!kind && image != null, staleTime: 0, gcTime: 0,
});
export const useTask = (id: string | null) => useQuery({ queryKey: ['task', id], queryFn: () => get<any>(`/api/comfy/task/${encodeURIComponent(id!)}`), enabled: !!id });

const inv = (...keys: string[]) => Promise.all(keys.map(k => queryClient.invalidateQueries({ queryKey: [k] })));
/** What to read again after a change. */
export const refresh = {
  /** names (aliases, categories, notes): everything that shows them, the queue too */
  names: () => inv('facets', 'facet', 'nav', 'images', 'image', 'prompts', 'queue', 'models'),
  /** new or moved images (a scan, a move, a delete) */
  images: () => inv('facets', 'facet', 'nav', 'images', 'image', 'prompts'),
  /** stars changed: counts only, the gallery stays as it is (even sorted or filtered by stars) */
  stars: () => inv('facets'),
  queue: () => inv('queue', 'status'),
  prefs: () => inv('prefs'),
  workflows: () => inv('workflows', 'gen-template'),
  models: () => inv('models', 'facets', 'images'),
};
