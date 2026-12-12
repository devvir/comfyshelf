// The frames of images being generated: one place, read the same way by everything that shows one (the live
// preview, a job's card, the side panel).
//
// The server gives the latest frame and says whose it is (x-job). Each job's latest frame is kept under the job's
// id, for the last few jobs: a job that just finished still has its last frame until its image arrives, and a view
// asking for a job gets that job's frame or nothing, never another job's.
import { useEffect, useRef, useState } from 'react';
import { create } from 'zustand';
import type { ComfyStatus } from '../../api/types';

const KEEP = 4;  // jobs whose last frame is kept
const useFrameStore = create<{ latest: string | null; byJob: Record<string, string> }>(() => ({ latest: null, byJob: {} }));

function took(url: string, job: string | null) {
  const was = useFrameStore.getState(), byJob = { ...was.byJob };
  const old = job ? [byJob[job]] : was.latest && !Object.values(byJob).includes(was.latest) ? [was.latest] : [];
  if (job) { delete byJob[job]; byJob[job] = url; }  // the newest last
  for (const k of Object.keys(byJob).slice(0, -KEEP)) { old.push(byJob[k]); delete byJob[k]; }
  useFrameStore.setState({ latest: url, byJob });
  setTimeout(() => old.forEach(u => u && URL.revokeObjectURL(u)), 1000);  // once nothing draws them any more
}

/** The latest frame of this job (null: none yet, or not a job). */
export const useFrame = (job: string | null | undefined) => useFrameStore(s => (job && s.byJob[job]) || null);
/** The latest frame, whoever's (the live preview's box). */
export const useLatestFrame = () => useFrameStore(s => s.latest);

/** Frames fetched at the server's pace (each new step's right away) while on is true. What to say when there is none. */
export function useFramePolling(on: boolean, st: ComfyStatus | undefined): string | null {
  const [msg, setMsg] = useState<string | null>('Waiting for ComfyUI…');
  const etag = useRef<string | null>(null), timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const busy = !!st && st.running + st.pending > 0, step = st?.live?.progress?.frame;
  useEffect(() => {
    if (!on) return;
    let alive = true;
    const poll = async () => {
      clearTimeout(timer.current);
      let next = 5000;
      try {
        const r = await fetch('/api/comfy/preview', { headers: etag.current ? { 'if-none-match': etag.current } : {}, cache: 'no-store' });
        next = Math.max(1000, parseInt(r.headers.get('x-refresh-ms') || '', 10) || 5000);
        if (!alive) return;
        if (r.status === 200) {
          etag.current = r.headers.get('etag');
          took(URL.createObjectURL(await r.blob()), r.headers.get('x-job'));
          setMsg(null);
        } else if (r.status === 204) { setMsg('No preview yet'); etag.current = null; next = 1500; }
        else if (r.status !== 304) {
          let m = 'No preview'; try { m = (await r.json()).detail || m; } catch { /* not JSON */ }
          setMsg(m); next = 15000;
        }
      } catch { next = 5000; }
      if (alive) timer.current = setTimeout(poll, busy ? next : 10000);
    };
    void poll();
    return () => { alive = false; clearTimeout(timer.current); };
  }, [on, busy, step]);
  return msg;
}
