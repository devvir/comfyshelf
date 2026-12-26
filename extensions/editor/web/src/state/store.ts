/** The page's one store: everything the views show is read from here, the same way by each. */
import { useSyncExternalStore } from 'react';
import type { Capabilities, Clip, DocView, Job, Project } from '../model';

export interface Selection {
  clips: string[];
  transition: string | null;
}

/** Clips as they were copied, each with the track it was on. */
export interface Copied { track: string; kind: 'video' | 'audio'; clip: Clip }

export interface EditorState {
  caps: Capabilities | null;
  doc: DocView | null;       // the project as the server last confirmed it
  shown: Project | null;     // what the page shows: the confirmed project with the edits still on their way
  sending: number;           // edits, undos and redos not answered yet
  selection: Selection;
  playhead: number;          // a frame
  playing: boolean;
  copied: Copied[];
  tool: 'select' | 'cut';     // what a press on a clip does: choose and move it, or cut it there
  pickingSound: ((media: string | null) => void) | null;  // the sounds are open to choose one: told which
  zoom: number;              // pixels per second of the timeline
  ripple: boolean;
  snap: boolean;
  message: { text: string; tone: 'info' | 'error' } | null;
  jobs: Record<string, Job>;
}

export const INITIAL: EditorState = {
  caps: null, doc: null, shown: null, sending: 0, selection: { clips: [], transition: null }, playhead: 0, playing: false, copied: [], tool: 'select', pickingSound: null,
  zoom: 60, ripple: true, snap: true, message: null, jobs: {},
};

export class Store {
  private state: EditorState = INITIAL;
  private readonly listeners = new Set<() => void>();

  get = (): EditorState => this.state;

  set = (change: Partial<EditorState> | ((s: EditorState) => Partial<EditorState>)): void => {
    const part = typeof change === 'function' ? change(this.state) : change;
    this.state = { ...this.state, ...part };
    this.listeners.forEach((l) => l());
  };

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };
}

export function useStore<T>(store: Store, pick: (s: EditorState) => T): T {
  return useSyncExternalStore(store.subscribe, () => pick(store.get()));
}
