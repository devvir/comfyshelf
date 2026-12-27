// The extensions' page code (app/extensions): ES modules the page imports from the server, ours and those root
// installed alike. Each exports lists by name, added to the page's points (lib/points.ts), and builds on what is given
// here: the page's React and the 'comfyshelf' module, so there is one of each.
import * as React from 'react';
import * as jsx from 'react/jsx-runtime';
import * as dom from 'react-dom';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../api/client';
import { queryClient } from '../api/queries';
import type { components } from '../api/schema';
import { register, type ModuleUI, type TypeUI } from '../features/attributes/ui';
import { setSel } from '../features/attributes/selection';
import css from '../features/attributes/Filters.module.css';
import { contribute, contributing } from '../lib/points';
import { useUi } from '../store/ui';
import * as app from './index';

export type Extension = components['schemas']['Extension'];

declare global { interface Window { ComfyShelf?: unknown } }
const NONE: string[] = [];
window.ComfyShelf = { React, jsx, dom, app, ui: app, version: 1,
  // for the look of a filter (docs/dev/extensions.md): its picked values, and the sidebar's class names
  api: { usePicked: (key: string) => useUi(u => u.f[key]) ?? NONE, setPicked: setSel, css } };

const running = new Map<string, string>();  // the page code that runs, by extension: its address, which changes with it

/** What runs brought in line with what is on. One that fails is left out (the console says why). Each is run after
 *  those it builds on (its manifest's requires and uses), so what they offer is there when its code first runs. */
async function run(list: Extension[]) {
  const on = new Map(list.flatMap(e => e.page ? [[e.id, e.page] as const] : []));
  for (const id of contributing()) if (!on.has(id)) { contribute(id, null); running.delete(id); }
  const done = new Map<string, Promise<void>>();
  const one = (e: Extension, above: string[]): Promise<void> => {
    const page = on.get(e.id);
    if (!page || above.includes(e.id)) return Promise.resolve();
    let p = done.get(e.id);
    if (!p) {
      p = (async () => {
        await Promise.all([...(e.requires ?? []), ...(e.uses ?? [])].flatMap(id => { const o = list.find(x => x.id === id); return o ? [one(o, [...above, e.id])] : []; }));
        if (running.get(e.id) === page) return;
        running.set(e.id, page);
        try {
          const m = await import(/* @vite-ignore */ page) as Record<string, unknown> & { ui?: TypeUI | ModuleUI; uis?: (TypeUI | ModuleUI)[] };
          for (const x of [...(m.uis ?? []), ...(m.ui ? [m.ui] : [])]) register(x);
          contribute(e.id, m);
        } catch (x) { running.delete(e.id); console.error(`the page code of ${e.id} left out`, x); }  // eslint-disable-line no-console
      })();
      done.set(e.id, p);
    }
    return p;
  };
  await Promise.all(list.map(e => one(e, [])));
}

const KEY = ['extensions'];
const load = async () => { const list = await ok(client.GET('/api/extensions')); await run(list); return list; };
/** Every extension, once the page code of those that are on has run. */
export const useExtensions = () => useQuery({ queryKey: KEY, queryFn: load, staleTime: Infinity }).data;
export const extensionsRun = () => queryClient.ensureQueryData({ queryKey: KEY, queryFn: load, staleTime: Infinity });
/** One was switched, installed or removed: the list again, and everything they may have added to. */
export async function extensionsChanged(list?: Extension[]) {
  if (list) { queryClient.setQueryData(KEY, list); await run(list); } else await queryClient.invalidateQueries({ queryKey: KEY });
  for (const k of ['attributes', 'facets', 'images', 'facet', 'templates']) void queryClient.invalidateQueries({ queryKey: [k] });
}
