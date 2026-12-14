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
onEvent('image.gone', e => {
  const ids = (e.data.ids as number[] | undefined) ?? [];
  if (e.data.how === 'unqueued') closeOn(d => d?.kind === 'image' ? ids.includes(d.id) : d?.kind === 'current' && ids.includes(session().current ?? -1));
});
