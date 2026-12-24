// Naming prompts: an alias for one or several prompts ("category/name" puts it in a category), renaming
// a category, and keeping the sidebar's selection on what was renamed.
import { things } from '../../lib/format';
import { client, ok } from '../../api/client';
import { refresh } from '../../api/queries';
import { hopeful, over } from '../../api/hopeful';
import { K } from '../../api/keys';
import type { Card, ImagesPage } from '../../api/types';
import { toast } from '../../ui';
import { session } from '../../store/session';
import { ui } from '../../store/ui';

/** oldValues: the sidebar values these prompts had, so a selected entry that merged or split stays selected. */
export async function saveAlias(hashes: string[], alias: string, oldValues: string[] = []) {
  // the cards of these prompts show the name at once (api/hopeful.ts); the lists follow with the answer
  const these = new Set(hashes), named = (c: Card): Card => c.prompt_hash && these.has(c.prompt_hash) ? { ...c, prompt_alias: alias.trim() || null } : c;
  const r = await hopeful([over<ImagesPage | undefined>(K.images, d => d && { ...d, items: d.items.map(named) }), over<Card | undefined>(K.image, d => d && named(d))],
    () => ok(client.PUT('/api/prompts', { body: { hashes, alias } })));
  const sel = ui().f.prompt || [];
  if (oldValues.some(v => sel.includes(v)))
    ui().set({ f: { ...ui().f, prompt: sel.filter(v => !oldValues.includes(v)).concat(r.alias ? ['alias:' + r.alias] : hashes) } });
  await refresh.names();
  return r;
}

/** A category renamed: every alias in it, and the selection and open categories follow. */
export async function saveCategory(old: string, name: string) {
  const r = await ok(client.PUT('/api/prompt-categories', { body: { old, new: name } }));
  const to = (v: string) => v === 'cat:' + old ? (r.category ? 'cat:' + r.category : null)
    : v.startsWith(`alias:${old}/`) ? `alias:${r.category ? r.category + '/' : ''}${v.slice(old.length + 7)}` : v;
  const u = ui();
  if (u.f.prompt) u.set({ f: { ...u.f, prompt: u.f.prompt.map(to).filter((v): v is string => !!v) } });
  if (u.openCats.includes(old)) u.set({ openCats: u.openCats.filter(c => c !== old).concat(r.category ? [r.category] : []) });
  await refresh.names();
  return r;
}

/** The naming window for the prompts of some images. */
export function nameImages(items: Card[]) {
  const sel = items.filter(x => x.prompt_hash);
  if (!sel.length) return toast('No prompts in the selection');
  const hashes = [...new Set(sel.map(x => x.prompt_hash!))], aliases = [...new Set(sel.map(x => x.prompt_alias || ''))];
  const oldValues = [...new Set(sel.map(x => x.prompt_alias ? 'alias:' + x.prompt_alias : x.prompt_hash!))];
  session().set({ alias: {
    hashes, current: aliases.length === 1 ? aliases[0] : '',
    text: `${things(items)}, ${hashes.length} prompt${hashes.length > 1 ? 's' : ''}`,
    save: a => saveAlias(hashes, a, oldValues),
  } });
}

/** Categories open in the sidebar (several at once, remembered). */
export const catOpen = {
  has: (c: string) => ui().openCats.includes(c),
  add: (c: string) => { if (!catOpen.has(c)) ui().set({ openCats: [...ui().openCats, c] }); },
  toggle: (c: string) => ui().set({ openCats: catOpen.has(c) ? ui().openCats.filter(x => x !== c) : [...ui().openCats, c] }),
};
