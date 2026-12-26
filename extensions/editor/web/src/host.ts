/**
 * What the editor's page needs from the application around it. Nothing else crosses the boundary: the page knows
 * no routes, stores or components of its host.
 */
/** Kinds of media a host may be asked for: a "look" is a colour look file (.cube). */
export type MediaKind = 'video' | 'audio' | 'picture' | 'look';

export interface EditorHost {
  /** Where the editor's HTTP API answers, without a trailing slash (for example "/api/editor"). */
  api: string;
  /** How to make a request with the host's credentials. The browser's fetch by default. */
  fetch?: typeof fetch;
  /** Lets the person choose media from the host's library. Resolves to media ids; empty when they cancel. */
  pickMedia?: (kind: MediaKind | 'any', many: boolean) => Promise<string[]>;
  /** The kinds of media `pickMedia` can offer; an effect that needs another kind is not offered. Video, sound and
   * pictures by default. */
  picks?: MediaKind[];
  /** The name a piece of media goes by in the host (its file name by default). */
  mediaName?: (media: string) => string;
  /** Told when an export has finished, with the new media's id. */
  onExported?: (media: string) => void;
  /** Told when a frame has been saved as a picture, with the new media's id. */
  onFrameSaved?: (media: string) => void;
}

/** Colours and type the page draws with; any left out keep the editor's own dark look. */
export interface EditorTheme {
  background: string;
  surface: string;
  raised: string;
  border: string;
  text: string;
  dim: string;
  accent: string;
  accentText: string;
  danger: string;
  video: string;
  audio: string;
  playhead: string;
  font: string;
  radius: string;
}

export const DARK: EditorTheme = {
  background: '#141518',
  surface: '#1c1e22',
  raised: '#262930',
  border: '#33363e',
  text: '#e8e9ec',
  dim: '#9a9ea8',
  accent: '#4c8dff',
  accentText: '#ffffff',
  danger: '#ff5c5c',
  video: '#3a5f9e',
  audio: '#3d7a5a',
  playhead: '#ff4d4d',
  font: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
  radius: '6px',
};
