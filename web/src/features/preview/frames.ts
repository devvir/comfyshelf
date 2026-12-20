// The frames of images being generated: one place, read the same way by everything that shows one (the live
// preview, a job's card, the side panel).
//
// The server gives the latest frame and says whose it is (x-job). Each job's latest frame is kept under the job's
// id, for the last few jobs: a job that just finished still has its last frame until its image arrives, and a view
// asking for a job gets that job's frame or nothing, never another job's.
import { useEffect, useRef, useState } from 'react';
import { create } from 'zustand';
import type { ComfyStatus } from '../../api/types';
import { live } from '../../lib/events';

const KEEP = 4;  // jobs whose last frame is kept
const useFrameStore = create<{ latest: string | null; byJob: Record<string, string> }>(() => ({ latest: null, byJob: {} }));

/** shown: the frame of the job the preview box shows (the latest, for that box); another running job's is kept under its job only. */
function took(url: string, job: string | null, shown = true) {
  const was = useFrameStore.getState(), byJob = { ...was.byJob };
  const old = job ? [byJob[job]] : shown && was.latest && !Object.values(byJob).includes(was.latest) ? [was.latest] : [];
  if (job) { delete byJob[job]; byJob[job] = url; }  // the newest last
  for (const k of Object.keys(byJob).slice(0, -KEEP)) { old.push(byJob[k]); delete byJob[k]; }
  useFrameStore.setState({ latest: shown ? url : was.latest, byJob });
  setTimeout(() => old.forEach(u => u && URL.revokeObjectURL(u)), 1000);  // once nothing draws them any more
}

/** The latest frame of this job (null: none yet, or not a job). */
export const useFrame = (job: string | null | undefined) => useFrameStore(s => (job && s.byJob[job]) || null);
/** The latest frame, whoever's (the live preview's box). */
export const useLatestFrame = () => useFrameStore(s => s.latest);

/** Frames fetched as they come, while on is true: of every job running (a machine with several cards runs several at
 *  once). A job of ours says each new frame (job.progress, in the status), and its frame is fetched then; a job
 *  queued on the engine by something else says nothing, so its frames are asked for at the server's pace. What to say
 *  when the job the box shows has none. */
export function useFramePolling(on: boolean, st: ComfyStatus | undefined): string | null {
  const [msg, setMsg] = useState<string | null>('Waiting for ComfyUI…');
  const etags = useRef<Record<string, string | null>>({}), timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const busy = !!st && st.running + st.pending > 0, step = st?.live?.progress?.frame;
  const told = !!st?.task?.ours && live();  // its frames are said: nothing to ask for meanwhile (unless the events don't come through)
  // the job the preview box shows first: its frame is the box's
  const jobs = [...new Set([st?.running_id, ...(st?.running_ids ?? [])].filter((x): x is string => !!x))].join();
  useEffect(() => {
    if (!on) return;
    let alive = true;
    /** One job's latest frame ('': whichever the server shows this request). The wait it asks for before the next. */
    const one = async (job: string, shown: boolean) => {
      const r = await fetch(`/api/comfy/preview${job ? `?job=${encodeURIComponent(job)}` : ''}`, { headers: etags.current[job] ? { 'if-none-match': etags.current[job]! } : {}, cache: 'no-store' });
      let next = Math.max(1000, parseInt(r.headers.get('x-refresh-ms') || '', 10) || 5000);
      if (!alive) return next;
      if (r.status === 200) {
        etags.current[job] = r.headers.get('etag');
        took(URL.createObjectURL(await r.blob()), r.headers.get('x-job'), shown);
        if (shown) setMsg(null);
      } else if (r.status === 204) { if (shown) setMsg('No preview yet'); etags.current[job] = null; next = 1500; }
      else if (r.status !== 304 && shown) {
        let m = 'No preview'; try { m = (await r.json()).detail || m; } catch { /* not JSON */ }
        setMsg(m); next = 15000;
      }
      return next;
    };
    const poll = async () => {
      clearTimeout(timer.current);
      let next = 5000;
      try {
        const ids = jobs ? jobs.split(',') : [''];  // the first is the one the preview box shows
        next = Math.min(...await Promise.all(ids.map((job, i) => one(ids.length > 1 ? job : '', i === 0))));
      } catch { next = 5000; }
      if (alive && busy && !told) timer.current = setTimeout(poll, next);
    };
    void poll();
    return () => { alive = false; clearTimeout(timer.current); };
  }, [on, busy, step, jobs, told]);
  return msg;
}
