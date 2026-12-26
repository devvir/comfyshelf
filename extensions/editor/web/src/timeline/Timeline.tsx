import { type MouseEvent as ReactMouseEvent, type PointerEvent as ReactPointerEvent, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { EditData } from '../api/client';
import { type Clip, num, type Project, timecode, type Track } from '../model';
import { copy, cut, duplicate, moveTrack, paste, remove, seek, separateSound, silence, zoom } from '../state/commands';
import { useEditor, useEditorState } from '../state/context';
import { predict } from '../state/predict';
import { asShown, clipName, rateOf } from '../state/selectors';
import { Button } from '../ui/Button';
import { Menu, type MenuAt } from '../ui/Menu';
import { MenuButton } from '../ui/MenuButton';
import { Fades } from './Fades';
import { edgeRange, snapMove, snapPoints, snapTo } from './limits';
import { Thumbs, Wave } from './Media';

const HEAD = 132;       // the track names' column
const ROW = { video: 64, audio: 44 };
const SNAP_PX = 8;
const EDGE_PX = 8;      // how wide a clip's edge is to hold (.reel-edge)
const DRAG_PX = 4;      // a press that moves less is a click

interface Drag {
  kind: 'move' | 'start' | 'end';
  clip: Clip;
  track: Track;
  x: number;            // where the pointer went down
  y: number;
  moved: boolean;
  alone: boolean;       // pressed with no key held: a click chooses this clip alone
  edit: EditData | null;  // what letting go now would do
}

export function Timeline() {
  const e = useEditor();
  const shown = useEditorState((s) => s.shown);
  const doc = useEditorState((s) => s.doc);
  const zoomLevel = useEditorState((s) => s.zoom);
  const playhead = useEditorState((s) => s.playhead);
  const playing = useEditorState((s) => s.playing);
  const selection = useEditorState((s) => s.selection);
  const ripple = useEditorState((s) => s.ripple);
  const tool = useEditorState((s) => s.tool);
  const scroller = useRef<HTMLDivElement>(null);
  const rows = useRef(new Map<string, HTMLDivElement>());
  const scrubbing = useRef(false);  // the pointer is moving the playhead
  const [drag, setDrag] = useState<Drag | null>(null);
  const [menu, setMenu] = useState<MenuAt | null>(null);
  const closeMenu = useCallback(() => setMenu(null), []);
  const rate = rateOf(shown);
  const ppf = zoomLevel / rate;  // pixels per frame
  const project = useMemo(() => (drag?.edit && shown ? predict(shown, [drag.edit]) : shown), [drag, shown]);
  const order = useMemo(() => (project ? asShown(project) : []), [project]);
  const length = Math.max(project ? durationOf(project) : 0, Math.ceil(rate * 10));
  const width = (length + rate * 5) * ppf;

  useEffect(() => {  // while playing, the playhead stays in view
    const el = scroller.current;
    if (!el || !playing) return;
    const x = playhead * ppf;
    if (x < el.scrollLeft || x > el.scrollLeft + el.clientWidth - HEAD - 40) el.scrollLeft = Math.max(0, x - 80);
  }, [playhead, playing, ppf]);

  // zoomed, what is under the pointer stays there; by a button or a key, the playhead does (the middle, when it is out of sight)
  const held = useRef<{ frame: number; x: number } | null>(null), was = useRef(ppf);
  useLayoutEffect(() => {
    const el = scroller.current, before = was.current;
    was.current = ppf;
    if (!el || before === ppf) return;
    const seen = el.clientWidth - HEAD, line = e.store.get().playhead * before - el.scrollLeft;
    const at = held.current ?? (line >= 0 && line <= seen ? { frame: e.store.get().playhead, x: line } : { frame: (el.scrollLeft + seen / 2) / before, x: seen / 2 });
    held.current = null;
    const to = Math.max(0, at.frame * ppf - at.x);
    (el.firstElementChild as HTMLElement).style.minWidth = `max(100%, ${el.clientWidth + to}px)`;  // (room to scroll that far, in a short project)
    el.scrollLeft = to;
  }, [ppf, e]);
  useEffect(() => {  // (not React's onWheel: the browser would zoom the whole page too)
    const el = scroller.current;
    if (!el) return;
    const wheel = (ev: WheelEvent) => {
      if (!ev.ctrlKey && !ev.metaKey) return;
      ev.preventDefault();
      const x = ev.clientX - el.getBoundingClientRect().left - HEAD;
      held.current = x >= 0 ? { frame: (x + el.scrollLeft) / was.current, x } : null;
      zoom(e, Math.exp(-Math.max(-60, Math.min(60, ev.deltaY)) * 0.004));
    };
    el.addEventListener('wheel', wheel, { passive: false });
    return () => el.removeEventListener('wheel', wheel);
  }, [e, !project || !doc]);  // eslint-disable-line react-hooks/exhaustive-deps

  const frameAt = (clientX: number) => {
    const el = scroller.current!;
    return Math.max(0, Math.round((clientX - el.getBoundingClientRect().left - HEAD + el.scrollLeft) / ppf));
  };

  const trackAt = (clientY: number, kind: Track['kind']) => {
    for (const t of order) {
      const r = rows.current.get(t.id)?.getBoundingClientRect();
      if (r && clientY >= r.top && clientY < r.bottom) return t.kind === kind ? t : null;
    }
    return null;
  };

  const press = (ev: ReactPointerEvent, kind: Drag['kind'], track: Track, clip: Clip) => {
    if (ev.button !== 0) return;
    ev.stopPropagation();
    if (tool === 'cut') {
      const at = frameAt(ev.clientX);
      if (at > clip.start && at < clip.start + clip.length) e.actions.edit([{ edit: 'split', clip: clip.id, at }]);
      return;
    }
    if (kind !== 'move' && !ripple && track.transitions.some((t) => (kind === 'start' ? t.right : t.left) === clip.id)) {
      e.actions.say('That edge has a transition. Turn on Ripple to trim it.');
      return;
    }
    const s = e.store.get();
    const add = ev.ctrlKey || ev.metaKey || ev.shiftKey;
    const already = s.selection.clips.includes(clip.id);
    if (add) {
      e.store.set({ selection: { clips: already ? s.selection.clips.filter((x) => x !== clip.id) : [...s.selection.clips, clip.id], transition: null } });
    } else if (!already) {
      e.store.set({ selection: { clips: [clip.id], transition: null } });
    }
    (ev.target as Element).setPointerCapture(ev.pointerId);
    setDrag({ kind, clip, track, x: ev.clientX, y: ev.clientY, moved: false, alone: !add, edit: null });
  };

  const move = (ev: ReactPointerEvent) => {
    if (!drag || !shown) return;
    const dx = ev.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) < DRAG_PX && Math.abs(ev.clientY - drag.y) < DRAG_PX) return;
    const s = e.store.get();
    const together = drag.kind === 'move' && s.selection.clips.length > 1 && s.selection.clips.includes(drag.clip.id) ? s.selection.clips : null;
    const points = s.snap ? snapPoints(shown, s.playhead, ...(together ?? [drag.clip.id])) : [];
    const reach = SNAP_PX / ppf;
    const c = drag.clip;
    let edit: EditData | null;
    if (together) {  // several move as one, each on its track, none before the start
      const first = Math.min(...shown.tracks.flatMap((t) => t.clips.filter((x) => together.includes(x.id)).map((x) => x.start)));
      const by = Math.max(-first, snapMove(c.start + Math.round(dx / ppf), c.length, points, reach) - c.start);
      edit = by ? { edit: 'shift', clips: together, by } : null;
    } else if (drag.kind === 'move') {
      const target = trackAt(ev.clientY, drag.track.kind) ?? drag.track;
      const start = Math.max(0, snapMove(c.start + Math.round(dx / ppf), c.length, points, reach));
      edit = start === c.start && target.id === drag.track.id ? null : { edit: 'move', clip: c.id, start, ...(target.id !== drag.track.id ? { track: target.id } : {}) };
    } else {
      const { min, max } = edgeRange(drag.track, c, drag.kind, rate, s.ripple);
      const from = drag.kind === 'start' ? c.start : c.start + c.length;
      const to = Math.min(max, Math.max(min, snapTo(from + Math.round(dx / ppf), points, reach)));
      edit = to === from ? null : { edit: 'trim', clip: c.id, edge: drag.kind, to, ripple: s.ripple };
    }
    setDrag({ ...drag, moved: true, edit });
  };

  const release = (ev: ReactPointerEvent) => {
    if (drag?.edit) e.actions.edit([drag.edit]);
    else if (drag && !drag.moved && drag.kind === 'move' && drag.alone && ev.type === 'pointerup') {  // a click: that clip, and that moment of it
      e.store.set({ playing: false, selection: { clips: [drag.clip.id], transition: null } });
      seek(e, frameAt(ev.clientX));
    }
    setDrag(null);
  };

  const scrub = (ev: ReactPointerEvent) => {
    if (ev.button !== 0) return;
    ev.currentTarget.setPointerCapture(ev.pointerId);
    scrubbing.current = true;
    e.store.set({ playing: false });
    if (ev.type === 'pointerdown' && !(ev.currentTarget as HTMLElement).dataset.playhead) seek(e, frameAt(ev.clientX));
  };
  /** The playhead follows the pointer: to the nearest cut with Snap on, and past the edge of what is seen. */
  const follow = (ev: ReactPointerEvent) => {
    ev.stopPropagation();  // (once: a row's are not the space's around it too)
    if (drag) return move(ev);
    if (!scrubbing.current || !shown) return;
    const el = scroller.current!, r = el.getBoundingClientRect(), left = r.left + HEAD;
    if (ev.clientX > r.right - 16) el.scrollLeft += 12; else if (ev.clientX < left && el.scrollLeft > 0) el.scrollLeft -= 12;
    const to = frameAt(Math.min(r.right, Math.max(left, ev.clientX)));
    seek(e, e.store.get().snap ? snapTo(to, snapPoints(shown, 0, ''), SNAP_PX / ppf) : to);
  };
  const settle = (ev: ReactPointerEvent) => { ev.stopPropagation(); scrubbing.current = false; if (drag) release(ev); };
  const moves = { onPointerMove: follow, onPointerUp: settle, onPointerCancel: settle };
  /** The playhead's line is held anywhere. Where it stands on an edge of a chosen clip, that edge is held instead. */
  const hold = (ev: ReactPointerEvent) => {
    const at = (ev.clientX - scroller.current!.getBoundingClientRect().left - HEAD + scroller.current!.scrollLeft) / ppf, near = EDGE_PX / ppf;
    for (const t of order) {
      const r = rows.current.get(t.id)?.getBoundingClientRect();
      if (!r || ev.clientY < r.top || ev.clientY >= r.bottom) continue;
      for (const c of t.clips) {
        if (!selection.clips.includes(c.id) || at < c.start || at > c.start + c.length) continue;
        const kind = at - c.start < near ? 'start' : c.start + c.length - at < near ? 'end' : null;
        if (kind) return press(ev, kind, t, c);
      }
    }
    scrub(ev);
  };

  const clipMenu = (ev: ReactMouseEvent, track: Track, clip: Clip) => {
    ev.preventDefault();
    ev.stopPropagation();
    const at = frameAt(ev.clientX), s = e.store.get(), has = clip.facts.has_audio && num(clip.speed) !== 0;
    if (!s.selection.clips.includes(clip.id)) e.store.set({ selection: { clips: [clip.id], transition: null } });
    setMenu({ x: ev.clientX, y: ev.clientY, items: [
      { label: 'Split here', disabled: at <= clip.start || at >= clip.start + clip.length, run: () => e.actions.edit([{ edit: 'split', clip: clip.id, at }]) },
      '-',
      { label: 'Cut', keys: 'Ctrl+X', run: () => cut(e) },
      { label: 'Copy', keys: 'Ctrl+C', run: () => copy(e) },
      { label: 'Paste here', disabled: !s.copied.length, run: () => paste(e, at) },
      { label: 'Duplicate', keys: 'Ctrl+D', run: () => duplicate(e) },
      '-',
      { label: clip.silent ? 'Turn the sound on' : 'Mute', disabled: !has, run: () => silence(e, clip.id, !clip.silent) },
      ...(track.kind === 'video' ? [{ label: 'Separate the sound', disabled: !has || !!clip.silent, run: () => separateSound(e, clip.id) }] : []),
      { label: 'Select what follows', run: () => e.store.set({ selection: { clips: track.clips.filter((c) => c.start >= clip.start).map((c) => c.id), transition: null } }) },
      '-',
      { label: 'Delete', keys: 'Del', danger: true, run: () => remove(e) },
    ] });
  };
  const laneMenu = (ev: ReactMouseEvent, track: Track) => {
    ev.preventDefault();
    const at = frameAt(ev.clientX), after = track.clips.filter((c) => c.start > at);
    const gap = after.length ? Math.min(...after.map((c) => c.start)) - Math.max(0, ...track.clips.filter((c) => c.start <= at).map((c) => c.start + c.length)) : 0;
    setMenu({ x: ev.clientX, y: ev.clientY, items: [
      { label: 'Paste here', disabled: !e.store.get().copied.length, run: () => paste(e, at) },
      { label: 'Close the gap', disabled: gap <= 0, run: () => e.actions.edit([{ edit: 'shift', clips: after.map((c) => c.id), by: -gap }], 'Close the gap') },
    ] });
  };

  if (!project || !doc) return <section className="reel-timeline" />;
  const chosen = new Set(selection.clips);
  return (
    <section className="reel-timeline" aria-label="Timeline" data-tool={tool}>
      <div className="reel-timeline-bar">
        <Button icon="zoomOut" tip="Zoom out (−)" onClick={() => zoom(e, 1 / 1.5)} />
        <Button icon="zoomIn" tip="Zoom in (+)" onClick={() => zoom(e, 1.5)} />
        <Button icon="fit" tip="Fit the timeline" onClick={() => {
          const el = scroller.current;
          if (el) e.store.set({ zoom: Math.max(2, ((el.clientWidth - HEAD - 24) / Math.max(1, durationOf(project))) * rate) });
        }} />
        <span className="reel-dim">{project.width}×{project.height} · {Number(rate.toFixed(3))} fps</span>
      </div>
      <div className="reel-scroller" ref={scroller}>
        <div className="reel-lanes" style={{ width: width + HEAD }} onPointerDown={(ev) => { if (ev.target === ev.currentTarget) scrub(ev); }} {...moves}>
          <div className="reel-ruler" onPointerDown={scrub} {...moves}>
            <div className="reel-corner" style={{ width: HEAD }} />
            <Ticks length={length + rate * 5} rate={rate} ppf={ppf} />
            <i className="reel-tip" style={{ left: HEAD + playhead * ppf }} aria-hidden="true" />
          </div>
          {order.map((t, i) => (
            <div key={t.id} className={`reel-row reel-row-${t.kind}${t.hidden || t.muted ? ' reel-row-off' : ''}`} style={{ height: ROW[t.kind] }}
              ref={(el) => { if (el) rows.current.set(t.id, el); else rows.current.delete(t.id); }}>
              <TrackHead track={t} name={trackName(project, t)} top={order[i - 1]?.kind !== t.kind} bottom={order[i + 1]?.kind !== t.kind} />
              <div className="reel-lane" onPointerDown={(ev) => { if (ev.button === 0) e.store.set({ selection: { clips: [], transition: null } }); scrub(ev); }} {...moves} onContextMenu={(ev) => laneMenu(ev, t)}>
                {t.clips.map((c) => (
                  <ClipBox key={c.id} clip={c} track={t} ppf={ppf} rate={rate} selected={chosen.has(c.id)}
                    ghost={!!drag?.moved && drag.clip.id === c.id} onPress={press} onMove={move} onRelease={release} onMenu={clipMenu} />
                ))}
                {t.transitions.map((x) => {
                  const b = t.clips.find((c) => c.id === x.right);
                  if (!b) return null;
                  return (
                    <button key={x.id} className={`reel-transition${selection.transition === x.id ? ' reel-selected' : ''}`}
                      style={{ left: b.start * ppf, width: Math.max(6, x.length * ppf) }} data-tip={`${x.kind.replace(/_/g, ' ')} · ${timecode(x.length, rate)}`}
                      aria-label={`Transition: ${x.kind.replace(/_/g, ' ')}`}
                      onPointerDown={(ev) => { ev.stopPropagation(); e.store.set({ selection: { clips: [], transition: x.id } }); }} />
                  );
                })}
              </div>
            </div>
          ))}
          <div className="reel-playhead" data-playhead="true" style={{ left: HEAD + playhead * ppf }} aria-hidden="true" onPointerDown={hold} {...moves} />
        </div>
      </div>
      {menu && <Menu at={menu} onClose={closeMenu} />}
    </section>
  );
}

function durationOf(p: Project): number {
  return Math.max(0, ...p.tracks.flatMap((t) => t.clips.map((c) => c.start + c.length)));
}

function trackName(p: Project, t: Track): string {
  return `${t.kind === 'video' ? 'V' : 'A'}${p.tracks.filter((x) => x.kind === t.kind).findIndex((x) => x.id === t.id) + 1}`;
}

function TrackHead({ track, name, top, bottom }: { track: Track; name: string; top: boolean; bottom: boolean }) {
  const e = useEditor();
  return (
    <div className="reel-head" style={{ width: HEAD }}>
      <strong>{name}</strong>
      {track.kind === 'video' && (
        <Button icon={track.hidden ? 'eyeOff' : 'eye'} tip={track.hidden ? 'Show the track' : 'Hide the track'} active={track.hidden}
          onClick={() => e.actions.edit([{ edit: 'set_track', track: track.id, hidden: !track.hidden }])} />
      )}
      <Button icon={track.muted ? 'mute' : 'sound'} tip={track.muted ? 'Turn the sound on' : 'Mute the track'} active={track.muted}
        onClick={() => e.actions.edit([{ edit: 'set_track', track: track.id, muted: !track.muted }])} />
      <MenuButton icon="more" tip={`More for ${name}`} items={() => [
        { label: 'Move up', disabled: top, run: () => moveTrack(e, track.id, -1) },
        { label: 'Move down', disabled: bottom, run: () => moveTrack(e, track.id, 1) },
        '-',
        { label: 'Remove the track', danger: true, run: () => e.actions.edit([{ edit: 'remove_track', track: track.id }]) },
      ]} />
    </div>
  );
}

function ClipBox({ clip, track, ppf, rate, selected, ghost, onPress, onMove, onRelease, onMenu }: {
  clip: Clip; track: Track; ppf: number; rate: number; selected: boolean; ghost: boolean;
  onPress: (ev: ReactPointerEvent, kind: Drag['kind'], track: Track, clip: Clip) => void;
  onMove: (ev: ReactPointerEvent) => void; onRelease: (ev: ReactPointerEvent) => void;
  onMenu: (ev: ReactMouseEvent, track: Track, clip: Clip) => void;
}) {
  const e = useEditor();
  const width = Math.max(2, clip.length * ppf);
  const speed = num(clip.speed);
  const name = clipName(clip, e.host);
  // (each stops here: the lane under it has moves of its own)
  const stop = (f: (ev: ReactPointerEvent) => void) => (ev: ReactPointerEvent) => { ev.stopPropagation(); f(ev); };
  const handlers = { onPointerMove: stop(onMove), onPointerUp: stop(onRelease), onPointerCancel: stop(onRelease) };
  return (
    <div className={`reel-clip reel-clip-${track.kind}${selected ? ' reel-selected' : ''}${ghost ? ' reel-dragging' : ''}`}
      style={{ left: clip.start * ppf, width }} role="button" aria-pressed={selected} aria-label={name} tabIndex={-1}
      onPointerDown={(ev) => onPress(ev, 'move', track, clip)} {...handlers} onContextMenu={(ev) => onMenu(ev, track, clip)}>
      {track.kind === 'video' ? <Thumbs clip={clip} width={width} rate={rate} /> : <Wave clip={clip} width={width} rate={rate} />}
      <Fades clip={clip} width={width} ppf={ppf} rate={rate} selected={selected} />
      <span className="reel-clip-label">
        {name}
        {speed === 0 ? <em>held</em> : speed !== 1 && <em>{Number(speed.toFixed(2))}×</em>}
        {clip.reversed && <em>reversed</em>}
        {clip.silent && <em>muted</em>}
        {clip.effects.length > 0 && <em>fx {clip.effects.length}</em>}
      </span>
      <span className="reel-edge reel-edge-start" onPointerDown={(ev) => onPress(ev, 'start', track, clip)} {...handlers} aria-hidden="true" />
      <span className="reel-edge reel-edge-end" onPointerDown={(ev) => onPress(ev, 'end', track, clip)} {...handlers} aria-hidden="true" />
    </div>
  );
}

function Ticks({ length, rate, ppf }: { length: number; rate: number; ppf: number }) {
  const pxPerSecond = ppf * rate;
  const every = [0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600].find((s) => s * pxPerSecond >= 70) ?? 1200;
  const n = Math.ceil(length / rate / every);
  return (
    <div className="reel-ticks">
      {Array.from({ length: n + 1 }, (_, i) => (
        <span key={i} style={{ left: i * every * pxPerSecond }}>{timecode(Math.round(i * every * rate), rate)}</span>
      ))}
    </div>
  );
}
