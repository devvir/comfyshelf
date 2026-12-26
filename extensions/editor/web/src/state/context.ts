import { createContext, useContext } from 'react';
import type { Client } from '../api/client';
import type { EditorHost } from '../host';
import type { Actions } from './actions';
import { type EditorState, type Store, useStore } from './store';

export interface Editor {
  host: EditorHost;
  client: Client;
  store: Store;
  actions: Actions;
}

export const EditorContext = createContext<Editor | null>(null);

export function useEditor(): Editor {
  const e = useContext(EditorContext);
  if (!e) throw new Error('useEditor outside <VideoEditor>');
  return e;
}

export function useEditorState<T>(pick: (s: EditorState) => T): T {
  return useStore(useEditor().store, pick);
}
