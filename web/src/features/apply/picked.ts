// Who the points picked on a file's first frame, as SAM3 finds them (routes/applying.py, picked): asked for each time
// the points change, a moment after the last click. The answer is a job at the front of the queue; its picture (the
// frame with everything but the person dimmed) is read when it is done. A newer ask takes the older one out of the queue.
import { useEffect, useState } from 'react';
import { client, ok } from '../../api/client';
import { view, type Media } from '../canvas/media';

const EVERY_MS = 600, AFTER_MS = 350;

export function usePicked(iid: number, artifact: number | null | undefined, points: string | null): { src: string | null; busy: boolean; error: string | null } {
  const [state, setState] = useState<{ src: string | null; busy: boolean; error: string | null }>({ src: null, busy: false, error: null });
  useEffect(() => {
    if (!points) { setState({ src: null, busy: false, error: null }); return; }
    let gone = false, done = false, pid: string | null = null, timer: ReturnType<typeof setTimeout> | undefined;
    setState(s => ({ ...s, busy: true, error: null }));
    const poll = async () => {
      if (gone || !pid) return;
      try {
        const r = await ok(client.GET('/api/canvas/run/{prompt_id}', { params: { path: { prompt_id: pid } } }));
        if (gone) return;
        if (r.finished) {
          done = true;
          const pic = Object.values(r.outputs).flatMap(o => (o as { images?: Media[] }).images ?? [])[0];
          setState({ src: pic ? view(pic) : null, busy: false, error: r.error ? 'The person could not be found.' : pic ? null : 'The person could not be found.' });
          return;
        }
        timer = setTimeout(poll, EVERY_MS);
      } catch { if (!gone) setState(s => ({ ...s, busy: false })); }
    };
    timer = setTimeout(async () => {
      try {
        pid = (await ok(client.POST('/api/apply/{iid}/picked', { params: { path: { iid } }, body: { points, artifact: artifact ?? null } }))).prompt_id;
        if (gone) void client.POST('/api/queue/cancel', { body: { ids: [pid] } });
        else poll();
      } catch (e) { if (!gone) setState({ src: null, busy: false, error: (e as Error).message }); }
    }, AFTER_MS);
    return () => {
      gone = true;
      clearTimeout(timer);
      if (pid && !done) void client.POST('/api/queue/cancel', { body: { ids: [pid] } });  // a newer click asks again: this one is not wanted
    };
  }, [iid, artifact, points]);
  return state;
}
