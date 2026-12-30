// Move to another space: a picture's or video's menu offers the other spaces you may put things in (the server says
// which: access's profiles that say `adds`). With one space there is nowhere to move to, and no entry.
import { client, ok } from '../../api/client';
import { cardsGone } from '../../api/cards';
import { hopeful } from '../../api/hopeful';
import { refresh } from '../../api/queries';
import type { Card } from '../../api/types';
import type { ImageAction } from '../../app/imageMenu';
import { moveOn, nextAfter } from '../../app/leave';
import { accessNow } from '../../app/who';
import { plural, things } from '../../lib/format';
import { session } from '../../store/session';
import { toast, toastError } from '../../ui';

type Space = NonNullable<ReturnType<typeof accessNow>>['profiles'][number];

/** The spaces a creation can be moved to from the one you are in. */
export const elsewhere = (a = accessNow()): Space[] => (a?.profiles ?? []).filter(p => p.adds && p.id !== a?.profile?.id);

async function move(its: Card[], to: Space) {
  const ids = its.map(x => x.id), was = { picked: session().picked, current: session().current, detail: session().detail };
  moveOn(nextAfter(ids));  // (as when they are deleted: the next one is shown)
  try {
    const r = await hopeful(cardsGone(ids), () => ok(client.POST('/api/spaces/move', { body: { ids, to: to.id } })));
    const left = (r.skipped ?? []).map(s => `${plural(s.count, 'file')} left here. ${s.why}.`).join(' ');
    toast(`${things(its, r.moved)} moved to ${to.name}.${left ? ` ${left}` : ''}`);
  } catch (e) { session().set(was); toastError(e); }
  refresh.images();
}

export const imageMenu: ImageAction[] = [{
  id: 'space', label: 'Move to another space', order: 60,
  entry: (it, picked) => {
    const to = elsewhere(), its = (picked.length > 1 && picked.includes(it) ? picked : [it]).filter(x => !x.making && !x.trashed);
    if (!to.length || !its.length) return null;
    return { label: its.length > 1 ? `Move ${things(its)} to space` : 'Move to space', title: 'To another space of yours, with its collection, tags and artifacts',
      sub: to.map(p => ({ label: p.name, run: () => void move(its, p) })) };
  },
}];
