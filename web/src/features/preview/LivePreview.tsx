// The live preview: the running task's latest frame (zoomable), its settings on hover, step progress.
// Minimised, it's a pill in the corner. It opens by itself when tasks from here run, unless you closed it.
import { useEffect, useRef, useState } from 'react';
import { create } from 'zustand';
import { useStatus } from '../../api/queries';
import type { ComfyStatus, LiveTask } from '../../api/types';
import { clockDur, num, speed } from '../../lib/format';
import { dragToComfy, jobWorkflowUrl } from '../../lib/comfy';
import { autoOpenPreview, closePreview, openPreview, previewActive, useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { IconButton, KeyValues, Resizer, Zoomable, clamp, dragGhost } from '../../ui';
import { newTaskFromRunning, showRunning, taskMenu } from './comfy';
import s from './LivePreview.module.css';

const usePreview = create<{ url: string | null; job: string | null; watchers: number }>(() => ({ url: null, job: null, watchers: 0 }));  // job: whose frame
/** The latest frame (an object URL), for the side panel showing the running task. */
export const usePreviewUrl = () => usePreview(p => p.url) || '/api/comfy/preview';

/** This job's latest frame, if one has come (never another job's); frames are fetched while it is asked for (the
 *  live preview's box may be minimised). */
export function useLiveFrame(id: string | null): string | null {
  useEffect(() => {
    if (id == null) return;
    usePreview.setState(p => ({ watchers: p.watchers + 1 }));
    return () => usePreview.setState(p => ({ watchers: p.watchers - 1 }));
  }, [id]);
  return usePreview(p => id != null && p.job === id ? p.url : null);
}

/** The frame of the image being made: the live preview's while this job runs; its last one after (a copy, as the
 *  live preview moves on to the next job), until its image arrives. */
export function useJobFrame(id: string | null): string | null {
  const { data: st } = useStatus();
  const running = id != null && st?.running_id === id;
  const live = useLiveFrame(id);
  // each frame kept with its job: another job's (the one shown before, a job still waiting) is never shown for this one
  const last = useRef<{ id: string; url: string } | null>(null), [kept, setKept] = useState<{ id: string; url: string } | null>(null);
  useEffect(() => { if (running && live && id) last.current = { id, url: live }; }, [running, live, id]);
  useEffect(() => {
    const was = last.current;
    if (running || !was || was.id !== id || !was.url.startsWith('blob:')) return;
    let alive = true, mineUrl: string | null = null;
    fetch(was.url).then(r => r.blob()).then(b => { if (alive) { mineUrl = URL.createObjectURL(b); setKept({ id: was.id, url: mineUrl }); } }).catch(() => {});
    return () => { alive = false; if (mineUrl) URL.revokeObjectURL(mineUrl); setKept(null); };
  }, [running, id]);
  return id == null ? null : running ? live : kept?.id === id ? kept.url : null;
}


/** Polls the frame at the server's pace (each new step's frame right away). */
function useFrames(open: boolean, st: ComfyStatus | undefined) {
  const [msg, setMsg] = useState<string | null>('Waiting for ComfyUI…');
  const etag = useRef<string | null>(null), timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const busy = !!st && st.running + st.pending > 0, frame = st?.live?.progress?.frame;
  useEffect(() => {
    if (!open) return;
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
          const url = URL.createObjectURL(await r.blob()), old = usePreview.getState().url;
          usePreview.setState({ url, job: r.headers.get('x-job') }); setMsg(null);
          if (old) setTimeout(() => URL.revokeObjectURL(old), 1000);
        } else if (r.status === 204) { setMsg('No preview yet'); etag.current = null; next = 1500; }
        else if (r.status !== 304) {
          let m = 'No preview'; try { m = (await r.json()).detail || m; } catch { /* not JSON */ }
          setMsg(m); next = 15000;
        }
      } catch { next = 5000; }
      if (alive) timer.current = setTimeout(poll, busy ? next : 10000);
    };
    poll();
    return () => { alive = false; clearTimeout(timer.current); };
  }, [open, busy, frame]);
  return msg;
}

function Info({ t }: { t: LiveTask | null }) {
  if (!t) return null;
  const rows: [string, unknown][] = [['prompt', t.prompt_alias || (t.prompt_hash ? '#' + t.prompt_hash.slice(0, 8) : '')], ['model', t.model],
    ['loras', (t.loras || []).map(l => `${l.name} ${num(l.strength)}`).join(', ')], ['seed', t.seed], ['steps', t.steps],
    ['cfg', t.cfg == null ? null : num(t.cfg)], ['sampler', t.sampler ? `${t.sampler} | ${t.scheduler}` : null],
    ['denoise', t.denoise != null && t.denoise !== 1 ? num(t.denoise) : null], ['size', t.size]];
  return <div className={s.info}><KeyValues compact rows={rows.filter(([, v]) => v != null && v !== '').map(([k, v]) => [k, String(v)])} />
    {t.positive && <p>{t.positive}</p>}</div>;
}

export function LivePreview() {
  const { data: st } = useStatus();
  const open = useSession(x => x.preview.open), active = useSession(x => x.preview.active);
  // a press anywhere else: the preview no longer takes Esc, Enter and Space
  useEffect(() => {
    if (!active) return;
    const away = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) previewActive(false); };
    document.addEventListener('pointerdown', away, true);
    return () => document.removeEventListener('pointerdown', away, true);
  }, [active]);
  const pvw = useUi(u => u.pvw), set = useUi(u => u.set);
  const url = usePreview(p => p.url);
  const watched = usePreview(p => p.watchers > 0);
  const msg = useFrames(open || watched, st);
  const q = st?.ok ? st.running + st.pending : 0, t = st?.ok ? st.task : null, pr = st?.live?.progress;
  useEffect(() => { if (q && st?.ours) autoOpenPreview(); }, [q, st?.ours]);
  const steps = pr && pr.max ? `${pr.value}/${pr.max}` : '';
  let line = '';
  if (t?.running && pr) line = [pr.node_title, steps, speed(pr.sec_per_step ?? undefined), pr.left != null ? `${clockDur(pr.left)} left` : ''].filter(Boolean).join(' · ');
  else if (t?.running) line = `Running ${clockDur(t.elapsed)}${t.ours ? '' : ' · queued in ComfyUI'}`;
  else if (st?.ok && st.elsewhere) line = 'Another space is working';
  else if (t) line = 'Last job';
  const [maxH, setMaxH] = useState<number>();
  const box = useRef<HTMLDivElement>(null);
  // the whole box at most 80% of the window high: a taller frame shrinks to fit
  const fit = () => { const b = box.current, im = b?.querySelector('img'); if (b && im) setMaxH(Math.max(80, innerHeight * 0.8 - (b.offsetHeight - im.offsetHeight))); };
  useEffect(() => { addEventListener('resize', fit); return () => removeEventListener('resize', fit); }, []);
  if (!open) return (
    <button className={s.pill} data-busy={q > 0 || undefined} onClick={openPreview} title="Show the live preview">
      ▴ Preview {steps && <span>· {steps}</span>} {q > 0 && <span>· {q} queued</span>}
    </button>
  );
  return (
    <div ref={box} className={s.pv} style={{ width: clamp(pvw, 200, Math.min(1400, innerWidth - 32)) }} aria-label="Live preview"
      data-active={active || undefined} onPointerDownCapture={() => previewActive(true)}>
      <Resizer corner label="Resize preview" get={() => box.current?.offsetWidth || pvw} set={w => set({ pvw: clamp(w, 200, Math.min(1400, innerWidth - 32)) })} reset={300} sign={-1} />
      <header className={s.head}><b>Live preview</b><span className="muted">{q ? `· ${q} queued` : '· idle'}</span><span style={{ flex: 1 }} />
        <IconButton icon="minus" iconSize={15} size="sm" label="Minimise preview" tip="Minimize" onClick={closePreview} /></header>
      <Zoomable src={msg ? null : url} alt="Latest preview" className={s.img} imgStyle={{ width: '100%', maxHeight: maxH }} onImgLoad={fit} draggable
        onDragStart={e => {  // dragged out (onto ComfyUI's canvas), it carries its task's workflow
          if (!t?.prompt_id || (e.target as Element).closest('[data-ztools]')) return e.preventDefault();
          dragToComfy(e, jobWorkflowUrl(t.prompt_id, t.prompt_alias));
          e.dataTransfer.effectAllowed = 'copy';
          dragGhost(e, { img: e.currentTarget.querySelector('img') });
        }}
        onSingleClick={showRunning}
        onDoubleClick={newTaskFromRunning}
        onContextMenu={e => { e.preventDefault(); taskMenu(st?.running_id || null, e.clientX, e.clientY); }}>
        {msg && <div className={s.msg}>{msg}</div>}
        <Info t={t} />
      </Zoomable>
      <div className={s.bar} style={{ '--p': pr && pr.max ? pr.value / pr.max : 0 } as React.CSSProperties} data-on={!!(t?.running && pr && pr.max) || undefined} />
      <div className={s.foot} title={t?.running && t.ours && !st?.live?.connected ? 'Step progress is unavailable' : line}>{line}</div>
    </div>
  );
}
