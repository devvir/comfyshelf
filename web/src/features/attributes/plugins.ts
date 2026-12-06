// Installed modules' page code (app/attributes/installed.py): ES modules the page imports from the server, each
// exporting `ui` (a TypeUI or a ModuleUI) or `uis` (several). They build on what window.ComfyShelf gives them, the
// same React and the app's components, so they look and behave like the rest (docs/modules.md).
import * as React from 'react';
import * as jsx from 'react/jsx-runtime';
import * as ui from '../../ui';
import { useUi } from '../../store/ui';
import { setSel } from '../gallery/selection';
import css from '../gallery/Sidebar.module.css';
import { register, type ModuleUI, type TypeUI } from './ui';

declare global { interface Window { ComfyShelf?: unknown } }
const NONE: string[] = [];
/** What a module's page code may use besides React and the components: a filter's picked values, and the sidebar's look. */
const api = { usePicked: (key: string) => useUi(u => u.f[key]) ?? NONE, setPicked: setSel, css };
window.ComfyShelf = { React, jsx, ui, api, version: 1 };

const loaded = new Set<string>();

/** Each module's page code, once; one that fails is left out (the console says why). */
export async function loadPages(urls: string[]) {
  await Promise.all(urls.filter(u => !loaded.has(u)).map(async u => {
    loaded.add(u);
    try {
      const m = await import(/* @vite-ignore */ u) as { ui?: TypeUI | ModuleUI; uis?: (TypeUI | ModuleUI)[] };
      for (const x of [...(m.uis ?? []), ...(m.ui ? [m.ui] : [])]) register(x);
    } catch (e) { console.error(`module page ${u} left out`, e); }  // eslint-disable-line no-console
  }));
}
