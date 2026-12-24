// An image being made, in the side panel: its job read again when it starts or ends, and when an image arrives
// (its own: the panel then shows that image).
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';
import { session, type DetailTarget } from '../../store/session';
import { useUi } from '../../store/ui';

const again = gathered(() => void queryClient.invalidateQueries({ queryKey: [K.task] }), 150);
onEvent(['job.started', 'job.ended', 'image.arrived', 'stream.back'], again);

// The side panel belongs to the tab it was opened in: each tab has its own (open or not, and on what). Leaving a tab
// puts its panel aside; coming back shows it again.
const kept: Record<string, DetailTarget> = {};
useUi.subscribe((now, was) => {
  if (now.tab === was.tab) return;
  kept[was.tab] = session().detail;
  session().set({ detail: kept[now.tab] ?? null });
});

// A job that is cancelled is gone, and so is its image that was not generated yet: a side panel open on either closes
// (this tab's, and one put aside in another tab).
const closeOn = (on: (d: DetailTarget) => boolean) => {
  if (on(session().detail)) session().set({ detail: null });
  for (const tab of Object.keys(kept)) if (on(kept[tab])) kept[tab] = null;
};
// (a job that waited was shown by its card, which has an id of its own: card)
onEvent('job.ended', e => {
  if (e.data.state !== 'cancelled') return;
  const card = e.data.card as number | undefined;
  closeOn(d => d?.kind === 'task' ? d.id === e.data.id
    : card != null && (d?.kind === 'image' ? d.id === card : d?.kind === 'current' && session().current === card));
});
// A job changed card: it started (its waiting card became the row of the image it is generating), or went back in line
// (the other way). The side panel, the outlined card and the selection follow it from the one card to the other.
const follow = (pairs: number[][]): Set<number> => {
  const to = new Map(pairs.map(([a, b]) => [a, b] as const));
  if (!to.size) return new Set();
  const move = (d: DetailTarget): DetailTarget => d?.kind === 'image' && to.has(d.id) ? { kind: 'image', id: to.get(d.id)! } : d;
  const s = session();
  const picked = [...s.picked].some(i => to.has(i)) ? new Set([...s.picked].map(i => to.get(i) ?? i)) : s.picked;
  // (everything selected stays so: a job's card becoming its image's is no new selection)
  s.set({ detail: move(s.detail), current: s.current != null ? to.get(s.current) ?? s.current : s.current, picked,
    ...(s.pickedAll ? { pickedAll: true, except: s.except } : {}) });
  for (const tab of Object.keys(kept)) kept[tab] = move(kept[tab]);
  return new Set(to.keys());
};
onEvent('image.queued', e => { follow((e.data.was as number[][] | undefined) ?? []); });
onEvent('image.gone', e => {
  const moved = follow((e.data.was as number[][] | undefined) ?? []);
  const ids = ((e.data.ids as number[] | undefined) ?? []).filter(i => !moved.has(i));  // a card followed elsewhere is not closed
  if (e.data.how === 'unqueued') closeOn(d => d?.kind === 'image' ? ids.includes(d.id) : d?.kind === 'current' && ids.includes(session().current ?? -1));
});
// An image made from the one the side panel shows (an enhancement, an extension, a template's result): the panel
// shows the new one, once it is here. Only a panel still on the image it was made from moves (this tab's, or one put
// aside in another tab); the gallery's outlined card follows it there.
onEvent('image.followed', e => {
  const was = e.data.was as number, now = e.data.now as number;
  const on = (d: DetailTarget) => d?.kind === 'image' ? d.id === was : d?.kind === 'current' && session().current === was;
  const s = session();
  if (on(s.detail)) s.set(s.detail?.kind === 'current' ? { current: now } : { detail: { kind: 'image', id: now } });
  for (const tab of Object.keys(kept)) if (kept[tab]?.kind === 'image' && kept[tab]?.id === was) kept[tab] = { kind: 'image', id: now };
});
