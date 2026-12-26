// The video editor: each project in a tab of its own, and an entry in the menu of a video to edit it.
import { lazy, Suspense } from 'react';
import { isVideo, openDoc, openWork, toastError, type AppDef, type AppProps, type Card, type ImageAction } from 'comfyshelf';
import { API, mediaFor } from './picking';

// the editor and its player come the first time one is opened
const EditorPage = lazy(() => import('./EditorPage'));
const Editor = (p: AppProps) => <Suspense fallback={null}><EditorPage {...p} /></Suspense>;

export const apps: AppDef[] = [{ id: 'editor', label: 'Video editor', icon: 'video', order: 10, View: Editor,
  menu: () => [{ label: 'New project', run: () => void edit([]) }, { label: 'All projects', run: () => openWork('editor') }, '-', { label: 'Help', run: () => openDoc('guide/editor') }] }];

async function edit(videos: Card[]) {
  try {
    const media = await mediaFor(videos.map(v => v.id));
    const { startProject } = await import('../web/src/start');
    const name = videos.length > 1 ? `${videos.length} videos` : 'Untitled';
    openWork('editor', await startProject({ api: API }, media, name), name);
  } catch (e) { toastError(e); }
}

export const imageMenu: ImageAction[] = [{ id: 'edit', label: 'Edit in the video editor', keys: ['Alt+E'], order: 40,
  entry: (it, picked) => {
    if (it.making || !isVideo(it.path)) return null;
    const videos = (picked.includes(it) ? picked : [it]).filter(c => !c.making && isVideo(c.path));
    return { label: videos.length > 1 ? `Edit these ${videos.length}...` : 'Edit...', title: 'In the video editor', run: () => void edit(videos) };
  } }];
