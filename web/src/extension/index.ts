// What an extension's page code may use of ComfyShelf's page: `import { Button, call, toast } from 'comfyshelf'`. It
// imports this, React, and nothing else of the page's.
//
// Every name here is a promise (docs/dev/extensions.md). One that changes or goes raises the number an extension's
// manifest says ("api": app/extensions), and extensions made for the one before are switched off with a sentence saying
// so. Something missing is added here, on purpose.
import { request } from '../api/client';
import { refresh } from '../api/queries';
import { detailZoom } from '../features/detail/zoomRef';
import { session } from '../store/session';

export { create as createStore } from 'zustand';                         // a small store for what its views share

export * from '../ui';                                                     // the components, toast, ask, showMenu...
export { refresh };                                                        // lists read again: refresh.images(), refresh.queue()...
export { useImage } from '../api/queries';                                 // everything known of a file, by its id
export { isVideo } from '../lib/format';
export type { Card, ImageDetail } from '../api/types';
export type { ImageAction } from '../app/imageMenu';                       // imageMenu
export type { PanelSection } from '../app/panelSections';                  // sections
export type { AppDef, AppProps } from '../app/work';                        // apps
export { openWork } from '../app/work';                                    // openWork('movies', '12', 'Paula and George'): its work tab
export type { ToolDef } from '../app/tools';                               // tools
export type { WindowDef } from '../app/windows';                           // windows
export type { StatusDef } from '../app/status';                            // status
export type { MenuDef } from '../app/menu';                                // menu
export type { Command } from '../app/commands';                            // commands
export type { SettingsPageDef } from '../app/settingsPages';               // settingsPages
export type { ModuleUI, TypeUI } from '../features/attributes/ui';         // uis

/** A request to the server: call('POST', '/api/x/trim/videos/12', { start: 1 }). Its answer; a refusal throws, with a
 *  sentence to show (toastError). */
export const call = request;

/** The video the side panel plays, if it shows one. */
export const player = (): HTMLVideoElement | null => detailZoom()?.video() ?? null;

export const gallery = {
  /** This file is the gallery's current one: outlined, and shown by the side panel when it is open. */
  goTo(id: number) { session().set({ current: id }); },
};

export const panel = {
  /** The side panel on this file, which is the gallery's current one from now on. */
  show(id: number) {
    const s = session();
    s.set({ current: id, ...(s.detail?.kind === 'image' && { detail: { kind: 'image' as const, id } }) });
  },
};
