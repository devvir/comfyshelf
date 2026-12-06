// The Explorer's data: the sites and their filters, a page of models, a model, examples, downloads.
import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';

export type Card = components['schemas']['ExploreCard'];
export type Model = components['schemas']['ExploreModel'];
export type Version = components['schemas']['ExploreVersion'];
export type ModelFile = components['schemas']['ExploreFile'];
export type Picture = components['schemas']['ExplorePicture'];
export type Download = components['schemas']['ModelDownload'];
export interface Ask { source: string; q: string; type: string; base: string; sort: string; period: string }

export const useOptions = () => useQuery({ queryKey: ['explore-options'], queryFn: () => ok(client.GET('/api/explore/options')), staleTime: 300_000 });

/** Pages of models for what is asked, one after the other (each says where the next is). */
export const useModels = (ask: Ask, on: boolean) => useInfiniteQuery({
  queryKey: ['explore-models', ask], enabled: on, staleTime: 120_000, retry: false,
  initialPageParam: '',
  queryFn: ({ pageParam }) => ok(client.GET('/api/explore/models', { params: { query: { ...ask, after: pageParam } } })),
  getNextPageParam: last => last.next || undefined,
});

export const useModel = (source: string | null, id: string | null) => useQuery({
  queryKey: ['explore-model', source, id], enabled: !!source && !!id, staleTime: 120_000, retry: false,
  queryFn: () => ok(client.GET('/api/explore/model', { params: { query: { source: source!, id: id! } } })),
});

export const useExamples = (source: string, version: string | null, on: boolean) => useQuery({
  queryKey: ['explore-examples', source, version], enabled: on && !!version, staleTime: 300_000, retry: false,
  queryFn: () => ok(client.GET('/api/explore/examples', { params: { query: { source, version: version! } } })),
});

/** The downloads, looked at every second while one is on its way. */
export const useDownloads = (on: boolean) => useQuery({
  queryKey: ['explore-downloads'], enabled: on, queryFn: () => ok(client.GET('/api/explore/downloads')),
  refetchInterval: q => (q.state.data || []).some(d => d.state === 'queued' || d.state === 'downloading') ? 1000 : false,
});

export async function download(f: ModelFile, folder: string) {
  await ok(client.POST('/api/explore/downloads', { body: { url: f.url, folder, filename: f.name } }));
  await queryClient.invalidateQueries({ queryKey: ['explore-downloads'] });
}
export async function cancelDownload(id: string) {
  await ok(client.DELETE('/api/explore/downloads/{did}', { params: { path: { did: id } } }));
  await queryClient.invalidateQueries({ queryKey: ['explore-downloads'] });
}

export const size = (n: number) => !n ? '' : n >= 2 ** 30 ? `${(n / 2 ** 30).toFixed(1)} GB` : n >= 2 ** 20 ? `${Math.round(n / 2 ** 20)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
export const count = (n: number) => n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${(n / 1e3).toFixed(n >= 1e4 ? 0 : 1)}k` : String(n);
