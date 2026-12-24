// Queueing with an edited prompt that is another prompt already: asked first when that would change what the
// prompt (and so its images) has.
import { client, ok } from '../../api/client';
import { known } from '../attributes/api';
import type { Values } from '../attributes/Create';
import { textOf } from '../attributes/ui';
import { ask } from '../../ui';

/** An edited prompt that is another prompt already, with a collection, tags... of its own other than the fields
 *  hold: queueing gives them to that prompt, so to its images too. Asked first; true to go on. */
export async function keepsOrChanges(body: object, mine: Values): Promise<boolean> {
  const now = (await ok(client.POST('/api/gen/plan', { body: body as never }))).prompt_now;
  if (!now) return true;
  const all = known(), same = (x: unknown, y: unknown) => JSON.stringify(x ?? null) === JSON.stringify(y ?? null);
  const diff = Object.entries(now.attrs).map(([id, was]) => ({ a: all.find(a => a.id === id), was, will: mine[id] }))
    .filter((d): d is { a: NonNullable<typeof d.a>; was: unknown; will: unknown } => !!d.a && !same(d.was, Array.isArray(d.was) && d.will == null ? [] : d.will));
  if (!diff.length) return true;
  const files = `${now.images === 1 ? 'the file' : `the ${now.images} files`} made with this prompt`;
  const lines = diff.map(({ a, was, will }) => {
    const name = a.label.toLowerCase(), to = textOf(a, will);
    return `This prompt already has the ${name} ${textOf(a, was)}. ${will == null || (Array.isArray(will) && !will.length)
      ? `Queueing removes the ${name} from ${files}.` : `Queueing gives ${files} the ${name} ${to} instead.`}`;
  });
  return ask({ title: `Change the prompt's ${diff.map(d => d.a.label.toLowerCase()).join(' and ')}?`, message: lines.join(' '), action: 'Queue', cancel: 'Back' });
}
