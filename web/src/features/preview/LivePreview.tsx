// The live preview: the running task's latest frame (zoomable), its settings on hover, step progress.
// Minimised, it's a pill in the corner, and stays one (also over a reload) until you open it. Never touched, it
// opens by itself the first time tasks from here run.
import { useEffect, useRef, useState } from 'react';
import { useFrame, useFramePolling, useLatestFrame } from './frames';
import { K } from '../../api/keys';
import { queryClient, useStatus } from '../../api/queries';
import type { LiveTask } from '../../api/types';
import { clockDur, num, speed } from '../../lib/format';
import { dragToComfy, jobWorkflowUrl } from '../../lib/comfy';
import { autoOpenPreview, closePreview, openPreview, previewActive, usePreviewOpen, useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { IconButton, KeyValues, Pager, Resizer, Text, Zoomable, clamp, dragGhost } from '../../ui';
import { newTaskFromRunning, showRunning, taskMenu } from './comfy';
import s from './LivePreview.module.css';

/** The latest frame, for a picture of what is being generated (a placeholder before the first one). */
export const usePreviewUrl = () => useLatestFrame() || '/api/comfy/preview';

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
  const open = usePreviewOpen(), active = useSession(x => x.preview.active);
  // a press anywhere else: the preview no longer takes Esc, Enter and Space
  useEffect(() => {
    if (!active) return;
    const away = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) previewActive(false); };
    document.addEventListener('pointerdown', away, true);
    return () => document.removeEventListener('pointerdown', away, true);
  }, [active]);
  const pvw = useUi(u => u.pvw), set = useUi(u => u.set);
  const latest = useLatestFrame();
  const busy = !!st?.ok && st.running + st.pending > 0;
  const msg = useFramePolling(open || busy, st);  // while anything runs: a card or the side panel may show it with the box closed
  const q = st?.ok ? st.running + st.pending : 0, t = st?.ok ? st.task : null, pr = st?.live?.progress;
  useEffect(() => { if (q && st?.ours) autoOpenPreview(); }, [q, st?.ours]);
  // several jobs running (a machine with several cards): the box shows one, and turns to the others
  const runs = st?.ok ? st.running_ids ?? [] : [], at = Math.max(0, runs.indexOf(st?.running_id ?? ''));
  const turn = (by: number) => { useSession.getState().set({ previewJob: runs[(at + by + runs.length) % runs.length] }); void queryClient.invalidateQueries({ queryKey: [K.status] }); };
  const own = useFrame(runs.length > 1 ? st?.running_id : null);
  const url = runs.length > 1 ? own : latest;
  const steps = pr && pr.max ? `${pr.value}/${pr.max}` : '';
  // the box closed: what the engine is doing now, so a glance tells where the job is (Sampling 4/20, VAE decode...)
  const doing = t?.running && pr ? [pr.stage ?? pr.node_title, steps].filter(Boolean).join(' ') : t?.running ? 'Running' : '';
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
      ▴ Preview {doing && <span>· {doing}</span>} {q > 0 && <span>· {q} queued</span>}
    </button>
  );
  return (
    <div ref={box} className={s.pv} style={{ width: clamp(pvw, 200, Math.min(1400, innerWidth - 32)) }} aria-label="Live preview"
      data-active={active || undefined} onPointerDownCapture={() => previewActive(true)}>
      <Resizer corner label="Resize preview" get={() => box.current?.offsetWidth || pvw} set={w => set({ pvw: clamp(w, 200, Math.min(1400, innerWidth - 32)) })} reset={300} sign={-1} />
      <header className={s.head}><b>Live preview</b><span className="muted">{q ? `· ${q} queued` : '· idle'}</span><span style={{ flex: 1 }} />
        {runs.length > 1 && <Pager size={22} what="job" label={<Text span size="xs" c="dimmed">{at + 1} of {runs.length}</Text>} canPrev canNext onPrev={() => turn(-1)} onNext={() => turn(1)} />}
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
        {(msg || (runs.length > 1 && !url)) && <div className={s.msg}>{msg || 'No preview yet'}</div>}
        <Info t={t} />
      </Zoomable>
      <div className={s.bar} style={{ '--p': pr && pr.max ? pr.value / pr.max : 0 } as React.CSSProperties} data-on={!!(t?.running && pr && pr.max) || undefined} />
      <div className={s.foot} title={t?.running && t.ours && !st?.live?.connected ? 'Step progress is unavailable' : line}>{line}</div>
    </div>
  );
}
