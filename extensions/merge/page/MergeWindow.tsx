// Merge videos: the videos chosen, one row each, in the order they will follow each other. A row is dragged to another
// place (or moved with its arrows), and shown in the player beside the list, where the part of it to use is set on
// its strip of frames. Merge writes one new video beside the first; the videos merged stay as they are.
import { useEffect, useRef, useState } from 'react';
import { AliasText, Button, call, createStore, Dialog, frameAt, gallery, GhostButton, Group, IconButton, RangeStrip, refresh, Segmented, Text, toast, toastError,
  useImage, type Card, type RangeEnd } from 'comfyshelf';
import s from './Merge.module.css';

/** The videos chosen, in the order they were picked, while the window is open. */
const useMerge = createStore<{ cards: Card[] | null }>(() => ({ cards: null }));
export const open = (cards: Card[]) => useMerge.setState({ cards });

type Range = [number, number];  // the frames used, first and last
type Timing = { fps: number; count: number };
const secs = (t: number) => t < 60 ? `${t.toFixed(2)} s` : `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, '0')}`;
const nameOf = (c: Card) => c.path.split('/').pop() ?? '';

/** The video shown: played, and the part of it to use set on its frames. */
function Shown({ card, range, onRange, onTiming }: { card: Card; range: Range | null; onRange: (r: Range | null) => void; onTiming: (t: Timing) => void }) {
  const d = useImage(card.id).data, video = useRef<HTMLVideoElement>(null);
  const [active, setActive] = useState<RangeEnd>('end'), [at, setAt] = useState<number | null>(null);
  const ready = d?.id === card.id && !!d.fps && !!d.frame_count;
  const fps = ready ? d!.fps! : 0, count = ready ? d!.frame_count! : 0, last = Math.max(0, count - 1);
  useEffect(() => { if (ready) onTiming({ fps, count }); }, [ready, fps, count]);  // eslint-disable-line react-hooks/exhaustive-deps
  const [a, b] = range ?? [0, last], changed = a > 0 || b < last;
  const go = (f: number) => { const v = video.current; if (v && fps) { v.pause(); v.currentTime = (f + 0.5) / fps; } };
  const set = (r: Range, moved: RangeEnd) => { onRange(r[0] <= 0 && r[1] >= last ? null : r); setActive(moved); go(r[moved === 'start' ? 0 : 1]); };
  const nudge = (by: number) => set(active === 'start' ? [Math.min(b, Math.max(0, a + by)), b] : [a, Math.max(a, Math.min(last, b + by))], active);
  return <div className={s.shown}>
    <video ref={video} key={card.id} className={s.player} src={card.file} poster={card.thumb} controls muted playsInline
      onTimeUpdate={e => fps && setAt(frameAt(e.currentTarget.currentTime, fps))} />
    <div className={s.what} title={nameOf(card)}>{card.prompt_alias ? <AliasText alias={card.prompt_alias} /> : nameOf(card)}
      <span className={s.muted}> · {card.width}×{card.height}{card.model_alias || card.model ? ` · ${card.model_alias || card.model}` : ''}</span></div>
    {ready ? <>
      <RangeStrip count={count} value={[a, b]} at={at} active={active} onActive={setActive} label="Use" onChange={set} onSeek={go}>
        {(d!.frames ?? []).map(src => <img key={src} src={src} alt="" draggable={false} />)}
      </RangeStrip>
      <Group gap={4} wrap="nowrap">
        <IconButton icon="prev" label={`Move the ${active} back one frame`} tip={false} onClick={() => nudge(-1)} />
        <IconButton icon="next" label={`Move the ${active} forward one frame`} tip={false} onClick={() => nudge(1)} />
        <span className={s.range}>{secs((b - a + 1) / fps)}{changed && <span className={s.muted}> of {secs(count / fps)}</span>}</span>
        {changed && <GhostButton size="compact-sm" onClick={() => onRange(null)}>Whole video</GhostButton>}
      </Group>
    </> : <Text size="sm" c="dimmed">Reading the frames…</Text>}
  </div>;
}

function Merge({ cards, onClose }: { cards: Card[]; onClose: () => void }) {
  const [order, setOrder] = useState(cards), [ranges, setRanges] = useState<Record<number, Range>>({}), [timing, setTiming] = useState<Record<number, Timing>>({});
  const [shown, setShown] = useState(cards[0].id), [fit, setFit] = useState<'crop' | 'bars'>('crop'), [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState<number | null>(null), [drop, setDrop] = useState<{ id: number; after: boolean } | null>(null);
  const card = order.find(c => c.id === shown) ?? order[0];
  const move = (id: number, to: number) => setOrder(o => {
    const from = o.findIndex(c => c.id === id);
    if (from < 0 || to === from) return o;
    const next = o.filter(c => c.id !== id);
    next.splice(Math.max(0, Math.min(next.length, to)), 0, o[from]);
    return next;
  });
  const placed = () => {  // the row dragged, put before or after the row it was let go on
    if (drag != null && drop && drop.id !== drag) setOrder(o => {
      const it = o.find(c => c.id === drag)!, rest = o.filter(c => c.id !== drag), at = rest.findIndex(c => c.id === drop.id) + (drop.after ? 1 : 0);
      return [...rest.slice(0, at), it, ...rest.slice(at)];
    });
    setDrag(null); setDrop(null);
  };
  const length = (c: Card) => { const t = timing[c.id], r = ranges[c.id]; return r && t ? (r[1] - r[0] + 1) / t.fps : c.duration ?? null; };
  const total = order.reduce((a, c) => a + (length(c) ?? 0), 0), sized = order.some(c => c.width !== order[0].width || c.height !== order[0].height);
  const merge = async () => {
    setBusy(true);
    try {
      const parts = order.map(c => { const r = ranges[c.id], t = timing[c.id]; return r && t ? { id: c.id, start: (r[0] + 0.5) / t.fps, end: (r[1] + 0.5) / t.fps } : { id: c.id }; });
      const made = await call<{ id: number }>('POST', '/api/x/merge/videos', { parts, fit });
      refresh.images();
      gallery.goTo(made.id);
      toast(`${order.length} videos were merged into a new video. The videos merged are still in the gallery.`);
      onClose();
    } catch (e) { toastError(e); } finally { setBusy(false); }
  };
  return <div className={s.merge}>
    <ol className={s.list} aria-label="Videos, in order">
      {order.map((c, i) => <li key={c.id} className={s.row} draggable data-shown={c.id === card.id || undefined} data-dragged={drag === c.id || undefined}
        data-drop={drop?.id === c.id && drag !== c.id ? (drop.after ? 'after' : 'before') : undefined}
        onDragStart={e => { setDrag(c.id); e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', String(c.id)); }}
        onDragOver={e => { if (drag == null) return; e.preventDefault(); const r = e.currentTarget.getBoundingClientRect(); setDrop({ id: c.id, after: e.clientY > r.top + r.height / 2 }); }}
        onDrop={e => { e.preventDefault(); placed(); }} onDragEnd={() => { setDrag(null); setDrop(null); }}>
        <span className={s.grip} title="Drag to reorder" aria-hidden>⋮⋮</span>
        <span className={s.n}>{i + 1}</span>
        <button type="button" className={s.thumb} aria-label={`Show video ${i + 1}`} onClick={() => setShown(c.id)}><img src={c.thumb} alt="" draggable={false} /></button>
        <span className={s.name} title={nameOf(c)}>{c.prompt_alias ? <AliasText alias={c.prompt_alias} /> : nameOf(c)}
          <span className={s.muted}>{length(c) != null ? secs(length(c)!) : ''}{ranges[c.id] ? ' · trimmed' : ''}</span></span>
        <IconButton icon="▲" label="Move earlier" tip={false} size={24} disabled={i === 0} onClick={() => move(c.id, i - 1)} />
        <IconButton icon="▼" label="Move later" tip={false} size={24} disabled={i === order.length - 1} onClick={() => move(c.id, i + 1)} />
        <IconButton icon="details" label="Show and trim" size={26} iconSize={16} onClick={() => setShown(c.id)} />
        <IconButton icon="×" label="Leave out" size={24} disabled={order.length <= 2}
          onClick={() => { setOrder(o => o.filter(x => x.id !== c.id)); if (shown === c.id) setShown(order.find(x => x.id !== c.id)!.id); }} />
      </li>)}
    </ol>
    <Shown card={card} range={ranges[card.id] ?? null} onTiming={t => setTiming(m => m[card.id]?.count === t.count && m[card.id]?.fps === t.fps ? m : { ...m, [card.id]: t })}
      onRange={r => setRanges(m => { const n = { ...m }; if (r) n[card.id] = r; else delete n[card.id]; return n; })} />
    <div className={s.foot}>
      <Text size="sm" c="dimmed">{order.length} videos · {secs(total)} · {order[0].width}×{order[0].height}, as the first video</Text>
      <span style={{ flex: 1 }} />
      <label className={s.fit} title="A video of another size than the first" data-off={!sized || undefined}>Other sizes
        <Segmented size="xs" value={fit} disabled={!sized} onChange={setFit} data={[['crop', 'Crop'], ['bars', 'Bars']]} /></label>
      <Button onClick={onClose} disabled={busy}>Cancel</Button>
      <Button tone="primary" loading={busy} onClick={merge}>Merge {order.length} videos</Button>
    </div>
  </div>;
}

export function MergeWindow() {
  const cards = useMerge(m => m.cards), close = () => useMerge.setState({ cards: null });
  return <Dialog opened={!!cards} onClose={close} size={1100} title="Merge videos">
    {cards && <Merge key={cards.map(c => c.id).join()} cards={cards} onClose={close} />}
  </Dialog>;
}
