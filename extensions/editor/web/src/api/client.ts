import type { EditorHost } from '../host';
import type { Capabilities, DocView, Job, ProjectSummary, SourceFacts } from '../model';

/** A piece of music or a recording the editor keeps. */
export interface Sound { media: string; name: string; facts: SourceFacts }

/** A refused request: the status and the server's sentence; on a conflict, the project as it is now. */
export class ApiError extends Error {
  constructor(readonly status: number, message: string, readonly current?: DocView) {
    super(message);
  }
}

export type EditData = Record<string, unknown> & { edit: string };

/** The editor's HTTP API (version 1), through the host's fetch. */
export class Client {
  private readonly base: string;
  private readonly fetcher: typeof fetch;

  constructor(host: EditorHost) {
    this.base = `${host.api}/v1`;
    this.fetcher = host.fetch ?? ((...a) => fetch(...a));
  }

  url(path: string): string {
    return `${this.base}${path}`;
  }

  private async call<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
    const res = await this.fetcher(this.url(path), {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
    if (res.status === 204) return undefined as T;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new ApiError(res.status, data.detail || `The editor answered ${res.status}.`, data.current);
    return data as T;
  }

  capabilities = () => this.call<Capabilities>('GET', '/capabilities');
  projects = () => this.call<ProjectSummary[]>('GET', '/projects');
  create = (body: { name: string; sources?: string[]; width?: number; height?: number; rate?: string }) =>
    this.call<DocView>('POST', '/projects', body);
  get = (id: string, signal?: AbortSignal) => this.call<DocView>('GET', `/projects/${id}`, undefined, signal);
  remove = (id: string) => this.call<void>('DELETE', `/projects/${id}`);
  edit = (id: string, edits: EditData[], revision: number, label?: string) =>
    this.call<DocView>('POST', `/projects/${id}/edits`, { edits, revision, label });
  undo = (id: string, revision: number) => this.call<DocView>('POST', `/projects/${id}/undo`, { revision });
  redo = (id: string, revision: number) => this.call<DocView>('POST', `/projects/${id}/redo`, { revision });
  exportVideo = (id: string, name?: string) => this.call<Job>('POST', `/projects/${id}/export`, { name });
  saveFrame = (id: string, at: number) => this.call<{ media: string }>('POST', `/projects/${id}/frames`, { at });
  findShots = (id: string, clip: string, sensitivity: number) => this.call<Job>('POST', `/projects/${id}/shots`, { clip, sensitivity });
  job = (id: string) => this.call<Job>('GET', `/jobs/${id}`);
  cancel = (id: string) => this.call<Job>('POST', `/jobs/${id}/cancel`);
  facts = (media: string) => this.call<SourceFacts>('GET', `/media/facts?id=${encodeURIComponent(media)}`);
  peaks = (media: string, perSecond: number) => this.call<number[]>('GET', `/media/peaks?id=${encodeURIComponent(media)}&per_second=${perSecond}`);

  sounds = () => this.call<Sound[]>('GET', '/sounds');
  addSound = async (file: File): Promise<Sound> => {
    const res = await this.fetcher(this.url(`/sounds?name=${encodeURIComponent(file.name)}`), { method: 'POST', headers: { 'Content-Type': file.type || 'application/octet-stream' }, body: file });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new ApiError(res.status, data.detail || (res.status === 413 ? 'This file is too large.' : `The editor answered ${res.status}.`));
    return data as Sound;
  };
  removeSound = (media: string) => this.call<void>('DELETE', `/sounds?id=${encodeURIComponent(media)}`);
  soundFile = (media: string) => this.url(`/sounds/file?id=${encodeURIComponent(media)}`);

  playlist = (id: string, width: number, revision: number, look: string) =>
    this.url(`/projects/${id}/preview.m3u8?width=${width}&r=${revision}&l=${look}`);
  frame = (id: string, at: number, width: number, revision: number, look: string) =>
    this.url(`/projects/${id}/frames/${at}.jpg?width=${width}&r=${revision}&l=${look}`);
  still = (media: string, at: number, width: number) =>
    this.url(`/media/still?id=${encodeURIComponent(media)}&at=${at.toFixed(3)}&width=${width}`);
  events = () => this.url('/events');
}
