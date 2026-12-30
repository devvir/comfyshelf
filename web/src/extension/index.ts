// What an extension's page code may use of ComfyShelf's page: `import { Button, call, toast } from 'comfyshelf'`. It
// imports this, React, and nothing else of the page's.
//
// Every name here is a promise (docs/dev/extensions.md). One that changes or goes raises the number an extension's
// manifest says ("api": app/extensions), and extensions made for the one before are switched off with a sentence saying
// so. Something missing is added here, on purpose.
import { useEffect, useSyncExternalStore } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ApiError, request } from '../api/client';
import { queryClient, refresh } from '../api/queries';
import { detailZoom } from '../features/detail/zoomRef';
import { applicable, applicableNow } from '../features/apply/applying';
import { onEvent } from '../lib/events';
import { offeredBy, onPoints, pointsVersion } from '../lib/points';
import { useShownArtifact } from '../features/artifacts/artifacts';
import { session } from '../store/session';
import { ui } from '../store/ui';

export { create as createStore } from 'zustand';                         // a small store for what its views share

export * from '../ui';                                                     // the components, toast, ask, showMenu...
export { refresh };                                                        // lists read again: refresh.images(), refresh.queue()...
export { useImage } from '../api/queries';                                 // everything known of a file, by its id
export { counted, dur, isPicture, isVideo, kindOf, plural } from '../lib/format';
export type { PageKind } from '../lib/kinds';                                  // kinds: a kind of file the gallery holds, and how one is shown
export { errorText } from '../api/client';
export { download } from '../features/manager/actions';                    // a model file downloaded: download(url, folder, name)
export { WrittenSoFar, useWritten } from '../features/prompting/Written';       // what a language model has written so far (writing.ask's id)
export { onEvent, useEvent } from '../lib/events';                        // what happens on the server: onEvent('image.arrived', e => ...)
export { TextsEditor, type OwnTexts } from '../features/texts/TextsEditor'; // what a model is told, to read and change: <TextsEditor of="movies" />
export { openTexts } from '../features/texts/open';                         // the same in a window of its own: openTexts('movies')
export { openTemplate } from '../features/canvas/actions';                 // a template in the canvas
export { newTask } from '../features/gallery/actions';                     // New task opened on files of the gallery: newTask(it, picked, 'kind:i2v'), for a kind or a template
export { pick } from '../features/picker/picking';                         // files of the gallery, chosen in a window
export { asked } from '../features/queue/asking';                          // what became of a request for jobs (queue.ask), told to the user
export { firstReady, Needs, useNeeds, type Need } from '../features/needs/Needs';        // what it needs and does not have, offered: <Needs of="movies:writing" />
export { useTemplate, TemplateSettings, TemplateMemory, type TemplateForm } from '../features/apply/form';  // a template's settings, in a view of the extension's own
export type { Applicable, Card, ImageDetail, Queued } from '../api/types';
export { standsChanged, type ImageAction } from '../app/imageMenu';                       // imageMenu
export type { PanelSection } from '../app/panelSections';                  // sections
export type { TaskStep } from '../app/taskSteps';                          // taskSteps: a step of New task, before what is made of a file
export type { AppDef, AppProps } from '../app/work';                        // apps
export { openWork, closeWork } from '../app/work';                         // openWork('movies', '12', 'Paula and George'): its work tab
export type { ToolDef } from '../app/tools';                               // tools
export type { WindowDef } from '../app/windows';                           // windows
export type { StatusDef } from '../app/status';                            // status
export type { MenuDef } from '../app/menu';                                // menu
export type { Command } from '../app/commands';                            // commands
export type { SettingsPageDef } from '../app/settingsPages';               // settingsPages
export type { ModuleUI, TypeUI } from '../features/attributes/ui';         // uis

/** What another extension offers (the `offers` its page code exports), asked each time it is needed. null: that
 *  extension is switched off, not installed, or has not run yet. The asking one names it in its manifest, under
 *  "requires" or "uses". */
export const offered = <T>(extension: string): T | null => offeredBy(extension) as T | null;
/** The same in a component: shown again when that extension comes or goes. */
export function useOffered<T>(extension: string): T | null {
  useSyncExternalStore(onPoints, pointsVersion);
  return offered<T>(extension);
}

/** A page of Settings, by its name. */
export const openSettings = (page: string) => session().set({ settings: true, settingsPage: page });
/** New task, from words, for pictures that are the extension's own (pick's `own`): what it makes is kept with the
 * extension's pictures, never in the gallery. */
export const makeOwnPicture = (own: { id: string; label: string }) => session().set({ gen: { owner: own } });
/** A page of the documentation. */
export const openDoc = (doc: string) => ui().set({ tab: 'help', doc });

/** A request to the server: call('POST', '/api/x/trim/videos/12', { start: 1 }). Its answer; a refusal throws, with a
 *  sentence to show (toastError). */
export const call = request;
/** The status a refusal came with (409, ...). */
export const statusOf = (e: unknown): number | null => e instanceof ApiError ? e.status : null;

/** What the server has at an address of the extension's, kept while it is shown and read again when one of these events
 *  happens (and when the page is back in touch with the server). null: nothing to ask yet. */
export function useServer<T>(path: string | null, events: string[] = []) {
  const key = events.join();
  useEffect(() => path == null ? undefined : onEvent([...key.split(',').filter(Boolean), 'stream.back'], () => void queryClient.invalidateQueries({ queryKey: ['x', path] })), [path, key]);
  return useQuery<T>({ queryKey: ['x', path], enabled: path != null, queryFn: () => request('GET', path!) as Promise<T> });
}
/** What the server answered to a change, shown at once by every view of that address. A function is given what is shown
 *  now, to keep it when it is newer. */
export const setServer = <T>(path: string, value: T | ((now: T | undefined) => T)) => { queryClient.setQueryData<T>(['x', path], value as T); };

/** The templates that work on files of the gallery: as read (now: maybe none yet), or once they are. */
export const templates = { now: applicableNow, read: applicable };

/** The video the side panel plays, if it shows one. */
export const player = (): HTMLVideoElement | null => detailZoom()?.video() ?? null;

export const gallery = {
  /** This file is the gallery's current one: outlined, and shown by the side panel when it is open. */
  goTo(id: number) { session().set({ current: id }); },
};

/** An artifact's details, in a window (a file that left the gallery to be a part of a result). */
export const openArtifact = (id: number) => useShownArtifact.setState({ id });

export const panel = {
  /** The side panel opened on this file, wherever the page is. */
  open(id: number) { session().set({ current: id, detail: { kind: 'image', id } }); },
  /** The side panel, if it is open, on this file, which is the gallery's current one from now on. */
  show(id: number) {
    const s = session();
    s.set({ current: id, ...(s.detail?.kind === 'image' && { detail: { kind: 'image' as const, id } }) });
  },
};
