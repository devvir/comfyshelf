// What ComfyShelf tells a language model, or adds to what a video model reads (app/texts): the texts of the space, read
// once and changed at once, wherever they are shown.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { hopeful, over } from '../../api/hopeful';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { useEvent } from '../../lib/events';

export type TextSet = components['schemas']['TextSet'];
export type TextEntry = components['schemas']['TextEntry'];
export type Values = Record<string, string>;
/** Changes on top of the space's, by "set/entry": those of one movie. */
export type Over = Record<string, Values>;
const KEY = 'texts';
export const keyOf = (set: string, entry: string) => `${set}/${entry}`;

/** The sets of a part of the app ("movies"), or all of them. */
export function useTexts(of = '') {
  useEvent(['texts.changed', 'stream.back'], () => void queryClient.invalidateQueries({ queryKey: [KEY] }));
  return useQuery({ queryKey: [KEY, of], queryFn: () => ok(client.GET('/api/texts', { params: { query: { of } } })) as Promise<TextSet[]> });
}

const same = (a: Values, b: Values) => Object.keys(b).every(k => (a[k] ?? '').trim() === b[k].trim());
const each = (set: string, change: (e: TextEntry[]) => TextEntry[]) => over<TextSet[]>(KEY, all => all.map(s => s.id === set ? { ...s, entries: change(s.entries) } : s));
const one = (set: string, entry: string, change: (e: TextEntry) => TextEntry) => each(set, all => all.map(e => e.id === entry ? change(e) : e));

export const saveText = (set: string, entry: string, body: { values?: Values; label?: string; off?: boolean }) =>
  hopeful([one(set, entry, e => {
    const values = { ...e.values, ...body.values }, off = body.off ?? e.off;
    return { ...e, values, off, label: e.own && body.label?.trim() ? body.label.trim() : e.label, changed: !e.own && (off || !!e.first && !same(values, e.first)) };
  })], () => ok(client.PUT('/api/texts/{id}/{entry}', { params: { path: { id: set, entry } }, body: { values: body.values ?? {}, label: body.label, off: body.off } })));

/** As ComfyShelf has it again; one of the user's own is gone. */
export const dropText = (set: string, entry: string) =>
  hopeful([each(set, all => all.flatMap(e => e.id !== entry ? e : e.own ? [] : { ...e, values: { ...e.first! }, off: false, changed: false }))],
    () => ok(client.DELETE('/api/texts/{id}/{entry}', { params: { path: { id: set, entry } } })));

export async function addText(set: string, label: string, values: Values): Promise<string> {
  const { id } = await ok(client.POST('/api/texts/{id}', { params: { path: { id: set } }, body: { label, values } }));
  await queryClient.invalidateQueries({ queryKey: [KEY] });
  return id;
}
