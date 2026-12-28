// Zoom and pan for an image inside a box: wheel or trackpad pinch, touch pinch, drag to pan, and − + reset
// in the corner (on hover). The view stays while the image's src changes (the live preview's frames). With
// onSwipe, a finger swept across the image at its natural size reports its direction (the next or previous one).
// With beside too (the images on either side), the image follows the finger and its neighbour comes in next to
// it: let go past a third of the way, or flick, and it takes over; otherwise the image springs back. Zoomed in, a
// finger pans the image first; pulled on past its edge, the same happens, and the image that comes in is whole.
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { Button, IconButton } from '../atoms';
import { keepSound, playFromStart, soundOn } from './media';
import s from './Zoomable.module.css';

const MAX = 8, STEP = 1.5;

/** Zoom from outside (keys + − 0). */
export interface ZoomApi { in: () => void; out: () => void; reset: () => void; scale: () => number; video: () => HTMLVideoElement | null }

interface Props extends React.HTMLAttributes<HTMLDivElement> {
  src: string | null; alt?: string; imgStyle?: React.CSSProperties; onImgLoad?: () => void; children?: React.ReactNode;
  onSwipe?: (to: 'left' | 'right') => void;  // one finger swept across (zoomed in: pulled on past the image's edge)
  onSwipeUpDown?: (to: 'up' | 'down') => void;  // one finger swept up or down, at the natural size
  full?: string | null;  // the full-size file, when src is a lighter picture of it: fetched once zoomed in, then shown in its place
  placeholder?: string | null;  // a small picture of src, shown until src has loaded (a new src then starts empty, not on the last one)
  beside?: { left?: Beside | null; right?: Beside | null };  // what a swipe would bring in from each side (shown while dragging)
  own?: React.ReactNode;  // what is shown in place of the picture or the player, by a kind of file that shows itself (a 3D model, turned by hand): its gestures are its own
  onSingleClick?: () => void;  // a click on the image that isn't a pan, nor the first of a double-click (that's onDoubleClick's)
  bare?: boolean;  // the picture alone: no zoom controls
  idle?: boolean;  // nothing done for a moment (full screen): the controls and whatever buttons are laid over the picture fade away, in their place
  tools?: React.ReactNode;  // more controls for this picture, in the bar with the zoom's (top right)
  docked?: boolean;  // a phone: the children in a row over the picture and the controls in one under it, so neither covers it (nor a video's own controls)
  video?: boolean;  // src is a video: it plays, with its own controls; it fits, zooms and pans as an image does
  play?: { autoplay: boolean; loop: boolean };  // a video: whether it starts at once, and loops
}
const DBL_MS = 250, STILL = 4;  // ms to wait for a second click; px a click may move
const SWIPE = 60;  // px across for a swipe, and twice as far across as down (with nothing shown beside)
const TAKE = 1 / 3, FLICK = 0.5, FLICK_MIN = 24, SLIDE_MS = 200;  // share of the width to let go at; px/ms and px of a flick; the slide home
export interface Beside { src: string; thumb?: string }
const FADE_MS = 160;  // the neighbour's layer fading off the image that has become it
interface Slide { dx: number; settle?: boolean; taken?: 'left' | 'right'; from?: string | null; fade?: boolean;
  nb?: Beside }  // taken: the neighbour that came in, kept as it was then (beside moves on to the new image's neighbours)

// Whether the browser can show a part of a video inside its own box (Chrome, Edge). Where it cannot, a zoomed video is
// enlarged whole, controls included, as a picture is.
const HOLD_MS = 450, FAST = 2, SLOW = 0.5, CONTROLS_PX = 64;  // a long press on a playing video: how long, and the speeds
const QUIET_MS = 2000;  // how long a paused video's large play button stays
const inFrame = typeof CSS !== 'undefined' && CSS.supports('object-view-box', 'inset(0)');

export const Zoomable = forwardRef<ZoomApi, Props>(function Zoomable({ src, full, own, alt = '', imgStyle, onImgLoad, onSingleClick, onSwipe, onSwipeUpDown, beside, placeholder, bare, idle, tools, docked, video, play = { autoplay: true, loop: true }, children, className, ...rest }, ref) {
  const down = useRef<{ x: number; y: number } | null>(null), sweep = useRef<{ x: number; y: number; t: number } | null>(null), single = useRef<ReturnType<typeof setTimeout>>(undefined);
  const edge = useRef({ dx: 0, t: 0 });  // zoomed in: how far a finger has pulled past the image's edge, and since when
  const box = useRef<HTMLDivElement>(null), img = useRef<HTMLImageElement>(null);
  const z = useRef({ s: 1, x: 0, y: 0 });
  const [pct, setPct] = useState('1×');
  const [zoomed, setZoomed] = useState(false);
  const [panning, setPanning] = useState(false);
  const [slide, setSlide] = useState<Slide | null>(null);  // the image following a finger, or sliding home after it
  const slideT = useRef<ReturnType<typeof setTimeout>>(undefined), owed = useRef<{ to: 'left' | 'right'; nb: Beside } | null>(null);  // a swipe taken, not yet reported
  // a swipe taken: the neighbour is the picture here from that moment, whatever src still says (the one swept away
  // must not come back into view while its owner catches up); src moving on ends it
  const [over, setOver] = useState<Beside | null>(null), overT = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => { setOver(null); clearTimeout(overT.current); }, [src]);
  useEffect(() => () => clearTimeout(overT.current), []);
  // zoomed into a lighter picture: its full-size file is fetched, and takes its place once it is here (nothing blinks)
  const [sharp, setSharp] = useState<string | null>(null);
  useEffect(() => { setSharp(null); }, [src, full]);
  // A paused video is paused to be looked at: the player's large play button, over the middle of the picture, goes
  // after a moment, and zooming or dragging the picture does not bring it back. A tap, a click, a right click or a
  // key does, as in any player, for another moment.
  useEffect(() => {
    const v = img.current as unknown as HTMLVideoElement | null, area = box.current;
    if (!video || !v || !area || !(v instanceof HTMLVideoElement)) return;
    let t: ReturnType<typeof setTimeout> | undefined, from: { x: number; y: number } | null = null;
    const hide = () => { clearTimeout(t); t = setTimeout(() => { if (v.paused) v.dataset.quiet = ''; }, QUIET_MS); };
    const shown = () => { clearTimeout(t); delete v.dataset.quiet; if (v.paused) hide(); };
    const down = (e: PointerEvent) => { from = { x: e.clientX, y: e.clientY }; };
    const up = (e: PointerEvent) => { if (from && Math.hypot(e.clientX - from.x, e.clientY - from.y) < 6) shown(); from = null; };  // (a drag moves the picture: not a tap)
    const key = (e: KeyboardEvent) => { if (!['Shift', 'Control', 'Alt', 'Meta'].includes(e.key)) shown(); };
    v.addEventListener('pause', hide); v.addEventListener('play', shown);
    area.addEventListener('pointerdown', down); area.addEventListener('pointerup', up); area.addEventListener('contextmenu', shown);
    window.addEventListener('keydown', key);
    if (v.paused) hide();
    return () => { clearTimeout(t); v.removeEventListener('pause', hide); v.removeEventListener('play', shown);
      area.removeEventListener('pointerdown', down); area.removeEventListener('pointerup', up); area.removeEventListener('contextmenu', shown);
      window.removeEventListener('keydown', key); };
  }, [video, src, over?.src, sharp]);  // (the element is another one for each file shown)
  // A long press on a playing video changes its speed while it is held: the right half twice as fast, the left half at
  // half speed, as in the players of phones. Let go, and it plays as it did. A press that moves is a drag of the picture.
  const [held, setHeld] = useState<number | null>(null);
  useEffect(() => {
    const v = img.current as unknown as HTMLVideoElement | null, area = box.current;
    if (!video || !v || !area || !(v instanceof HTMLVideoElement)) return;
    let t: ReturnType<typeof setTimeout> | undefined, from: { x: number; y: number } | null = null, was = 1, on = false, just = 0;
    const end = () => { clearTimeout(t); from = null; if (on) { on = false; just = Date.now(); v.playbackRate = was; setHeld(null); } };
    const down = (e: PointerEvent) => {
      const r = v.getBoundingClientRect();
      if (e.button !== 0 || e.target !== v || v.paused || e.clientY > r.bottom - CONTROLS_PX) return;  // (its own controls are along the bottom)
      from = { x: e.clientX, y: e.clientY };
      const rate = e.clientX > r.left + r.width / 2 ? FAST : SLOW;
      clearTimeout(t);
      t = setTimeout(() => { if (!from || v.paused) return; was = v.playbackRate; on = true; v.playbackRate = rate; setHeld(rate); }, HOLD_MS);
    };
    const move = (e: PointerEvent) => { if (from && !on && Math.hypot(e.clientX - from.x, e.clientY - from.y) > 8) { clearTimeout(t); from = null; } };
    // letting go would be a click, which pauses: not after a hold. Nor does a long touch open a menu while it is held
    const click = (e: Event) => { if (e.target === v && Date.now() - just < 400) { e.preventDefault(); e.stopPropagation(); } };
    const menu = (e: Event) => { if (on) { e.preventDefault(); e.stopPropagation(); } };
    area.addEventListener('pointerdown', down, true); area.addEventListener('pointermove', move, true);
    // (not when the pointer leaves: a finger's press is taken over by the picture's own dragging, which is told as leaving
    // the video at once. The press ended before it began, and no finger ever changed the speed)
    for (const n of ['pointerup', 'pointercancel'] as const) area.addEventListener(n, end, true);
    area.addEventListener('click', click, true); area.addEventListener('contextmenu', menu, true);
    return () => { end(); area.removeEventListener('pointerdown', down, true); area.removeEventListener('pointermove', move, true);
      for (const n of ['pointerup', 'pointercancel'] as const) area.removeEventListener(n, end, true);
      area.removeEventListener('click', click, true); area.removeEventListener('contextmenu', menu, true); };
  }, [video, src, over?.src, sharp]);
  useEffect(() => {
    if (!zoomed || !full || full === src || sharp === full) return;
    const i = new Image();
    i.onload = () => setSharp(full);
    i.src = full;
    return () => { i.onload = null; };
  }, [zoomed, full, src, sharp]);
  const light = over?.src ?? src, show = !over && sharp ? sharp : light, small = over ? over.thumb : placeholder;
  const starts = !!video && play.autoplay;
  useEffect(() => { if (starts && img.current instanceof HTMLVideoElement) return playFromStart(img.current); }, [starts, show]);
  const [ready, setReady] = useState<string | null>(null);  // the picture that has loaded: the small one behind it is not needed any more
  const holder = small && ready !== light ? small : null;
  const report = () => {
    const o = owed.current; owed.current = null;
    if (!o) return;
    setOver(o.nb);
    clearTimeout(overT.current); overT.current = setTimeout(() => setOver(null), 1500);  // a swipe that led nowhere
    onSwipe?.(o.to);
  };
  useEffect(() => () => clearTimeout(slideT.current), []);
  // taken: the neighbour's layer stays in the middle, over the image, until the image itself has become it and is
  // ready to paint; then the layer fades off it (the same picture under it: nothing flashes)
  const landed = () => {
    const i = img.current;
    const fade = () => {
      setSlide(v => v?.taken ? { ...v, fade: true } : v);
      clearTimeout(slideT.current);
      slideT.current = setTimeout(() => setSlide(null), FADE_MS);
    };
    if (i?.decode) i.decode().then(fade, fade); else fade();
  };
  useEffect(() => { if (slide?.taken && !slide.fade && slide.from !== show && img.current?.complete) landed(); }, [show, slide]);  // eslint-disable-line react-hooks/exhaustive-deps

  // the image's layout box on screen, without the transform (transform-origin is its top left corner)
  const base = (i: HTMLImageElement) => {
    const c = box.current!.getBoundingClientRect();
    return { left: c.left + box.current!.clientLeft + i.offsetLeft, top: c.top + box.current!.clientTop + i.offsetTop, w: i.offsetWidth, h: i.offsetHeight };
  };
  // smaller than the box: centred; larger: no empty space at the edges
  const clampPan = (i: HTMLImageElement) => {
    const c = box.current!.getBoundingClientRect(), b = base(i), v = z.current;
    const fit = (t: number, off: number, size: number, room: number) => size <= room ? (room - size) / 2 - off : Math.min(-off, Math.max(room - size - off, t));
    v.x = fit(v.x, b.left - c.left, b.w * v.s, c.width);
    v.y = fit(v.y, b.top - c.top, b.h * v.s, c.height);
  };
  const apply = () => {
    const i = img.current, v = z.current; if (!i || !box.current) return;
    if (v.s <= 1) { v.s = 1; v.x = 0; v.y = 0; } else if (!(inFrame && i instanceof HTMLVideoElement)) clampPan(i);
    if (inFrame && i instanceof HTMLVideoElement) {
      // a video: the frame is zoomed inside the player, whose controls stay where they are and as large as they were
      const w = i.offsetWidth || 1, h = i.offsetHeight || 1, pc = (n: number) => `${Math.max(0, n * 100).toFixed(3)}%`;
      v.x = Math.min(0, Math.max(w * (1 - v.s), v.x)); v.y = Math.min(0, Math.max(h * (1 - v.s), v.y));
      i.style.setProperty('object-view-box', v.s === 1 ? 'none' : `inset(${pc(-v.y / v.s / h)} ${pc(1 - (w - v.x) / v.s / w)} ${pc(1 - (h - v.y) / v.s / h)} ${pc(-v.x / v.s / w)})`);
    } else i.style.transform = v.s === 1 ? '' : `translate(${v.x}px,${v.y}px) scale(${v.s})`;
    setPct((v.s < 10 ? v.s.toFixed(1).replace(/\.0$/, '') : String(Math.round(v.s))) + '×');
    setZoomed(v.s > 1);
  };
  const zoomAt = (k: number, cx: number, cy: number) => {
    const i = img.current, v = z.current; if (!i) return;
    const b = base(i), sc = Math.max(1, Math.min(MAX, v.s * k)), kk = sc / v.s;
    const px = cx - b.left, py = cy - b.top;  // the point under the cursor stays in place
    v.x = px - (px - v.x) * kk; v.y = py - (py - v.y) * kk; v.s = sc;
    apply();
  };
  const center = (k: number) => { const c = box.current!.getBoundingClientRect(); zoomAt(k, c.left + c.width / 2, c.top + c.height / 2); };
  const api: ZoomApi = { in: () => center(STEP), out: () => center(1 / STEP), reset: () => { z.current.s = 1; apply(); }, scale: () => z.current.s,
    video: () => img.current instanceof HTMLVideoElement ? img.current : null };
  useImperativeHandle(ref, () => api);

  useEffect(() => {
    const el = box.current!;
    const wheel = (e: WheelEvent) => {
      if (!img.current) return;
      e.preventDefault();
      const dy = e.deltaY * (e.deltaMode === 1 ? 16 : 1);
      zoomAt(Math.exp(-dy * (e.ctrlKey ? 0.01 : 0.0015)), e.clientX, e.clientY);  // ctrlKey: trackpad pinch
    };
    el.addEventListener('wheel', wheel, { passive: false });
    const ro = new ResizeObserver(apply);  // the panel or preview resized
    ro.observe(el);
    return () => { el.removeEventListener('wheel', wheel); ro.disconnect(); };
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps

  // pointers: one drags (when zoomed), two pinch
  const pts = useRef(new Map<number, { x: number; y: number }>()), last = useRef<{ x: number; y: number; d?: number } | null>(null);
  const gesture = () => {
    const p = [...pts.current.values()];
    if (p.length < 2) return p[0] ? { x: p[0].x, y: p[0].y } : null;
    return { x: (p[0].x + p[1].x) / 2, y: (p[0].y + p[1].y) / 2, d: Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) };
  };
  const up = (e: React.PointerEvent) => {
    if (!pts.current.delete(e.pointerId)) return;
    last.current = gesture();
    if (pts.current.size) return;
    setPanning(false);
    const w = sweep.current, pull = edge.current; sweep.current = null; edge.current = { dx: 0, t: 0 };
    if (w && onSwipeUpDown && e.type === 'pointerup') {  // up or down, twice as far as across: that way instead
      const dx = e.clientX - w.x, dy = e.clientY - w.y;
      if (Math.abs(dy) >= SWIPE && Math.abs(dy) > 2 * Math.abs(dx)) {
        if (slide) { clearTimeout(slideT.current); setSlide(null); }
        onSwipeUpDown(dy < 0 ? 'up' : 'down');
        return;
      }
    }
    if (!onSwipe || (!w && !pull.dx)) return;
    // across: from where the finger came down, or (zoomed in) only what it pulled past the image's edge
    const dx = w ? e.clientX - w.x : pull.dx, dy = w ? e.clientY - w.y : 0, since = w ? w.t : pull.t;
    if (!beside) {  // nothing to show beside: the swipe alone
      if (slide) setSlide(null);
      if (e.type === 'pointerup' && Math.abs(dx) >= SWIPE && Math.abs(dx) > 2 * Math.abs(dy)) {
        if (z.current.s > 1) { z.current.s = 1; apply(); }  // the next one is whole
        onSwipe(dx < 0 ? 'left' : 'right');
      }
      return;
    }
    if (!slide) return;
    const to = dx < 0 ? 'left' : 'right', width = box.current!.clientWidth, speed = Math.abs(dx) / Math.max(1, e.timeStamp - since);
    const take = e.type === 'pointerup' && !!incoming(dx) && (Math.abs(dx) > width * TAKE || (Math.abs(dx) > FLICK_MIN && speed > FLICK));
    clearTimeout(slideT.current);
    if (take) {
      const nb = incoming(dx)!;
      if (z.current.s > 1) { z.current.s = 1; apply(); }  // the one that comes in is whole
      setSlide({ dx: to === 'left' ? -width : width, settle: true, taken: to, from: show, nb });
      owed.current = { to, nb };
      slideT.current = setTimeout(() => { report(); slideT.current = setTimeout(() => setSlide(null), 2000); }, SLIDE_MS);  // (at the latest: an image that never loads)
    } else {
      setSlide({ dx: 0, settle: true });
      slideT.current = setTimeout(() => setSlide(null), SLIDE_MS);
    }
  };
  const incoming = (dx: number) => dx < 0 ? beside?.right : beside?.left;  // swept to the left: the one on the right comes in

  const controls = src && !bare && <div className={s.tools} data-ztools onDoubleClick={e => e.stopPropagation()}>
    <IconButton icon="minus" iconSize={15} size="sm" label="Zoom out" command="panel.zoom_out" onClick={api.out} />
    <span className={s.pct}>{pct}</span>
    <IconButton icon="plus" iconSize={15} size="sm" label="Zoom in" command="panel.zoom_in" onClick={api.in} />
    <Button tone="quiet" size="compact-xs" title="Reset (0)" onClick={api.reset}>Reset</Button>
    {tools && <><span className={s.sep} />{tools}</>}
  </div>;
  const picture = (
    <div ref={box} className={`${s.box} ${docked ? '' : className || ''}`} data-zoomed={zoomed || undefined} data-panning={panning || undefined} {...rest}
      data-slide={slide ? (slide.fade ? 'fade' : slide.settle ? 'settle' : 'drag') : undefined} data-holder={holder && !slide ? '' : undefined} data-idle={idle || undefined}
      style={{ ...rest.style, '--dx': (slide?.dx ?? 0) + 'px', ...(holder && !slide ? { background: `#000 url("${holder}") center / contain no-repeat` } : {}) } as React.CSSProperties}
      onPointerDown={e => {
        down.current = { x: e.clientX, y: e.clientY };
        if (!img.current || (e.target as Element).closest('[data-ztools], [data-nozoom]') || (e.pointerType === 'mouse' && e.button !== 0)) return;
        if (z.current.s === 1 && e.pointerType === 'mouse') return;  // nothing to pan; leaves clicks and double-clicks alone
        e.preventDefault();
        // a swipe: one finger, at the natural size; a second finger or a zoom calls it off
        if (slide) {  // touched again while it settles: that one is done now (reported, if it was taken), and this is a new start
          clearTimeout(slideT.current);
          report();
          setSlide(null);
        }
        sweep.current = !pts.current.size && z.current.s === 1 && e.pointerType !== 'mouse' && (onSwipe || onSwipeUpDown) ? { x: e.clientX, y: e.clientY, t: e.timeStamp } : null;
        edge.current = { dx: 0, t: 0 };
        pts.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
        e.currentTarget.setPointerCapture(e.pointerId);
        setPanning(true);
        last.current = gesture();
      }}
      onPointerMove={e => {
        if (!pts.current.has(e.pointerId)) return;
        pts.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
        const g = gesture()!, l = last.current!, v = z.current;
        if (v.s > 1 && pts.current.size === 1 && onSwipe && e.pointerType !== 'mouse') {
          // zoomed in, one finger: the image pans as far as it goes; what the finger moves past that pulls the image
          // off its place (the next one coming in), and moving back gives that up before the image pans again
          const pull = edge.current;
          let dx = g.x - l.x;
          if (pull.dx) {
            const n = pull.dx + dx;
            if (n * pull.dx > 0) { pull.dx = n; dx = 0; } else { pull.dx = 0; dx = n; }
          }
          const from = v.x;
          v.x += dx; v.y += g.y - l.y;
          apply();
          let past = dx - (v.x - from);
          if (Math.abs(past) < 0.01) past = 0;  // the sum's rounding, not a pull
          if (past && !pull.dx) pull.t = e.timeStamp;
          pull.dx += past;
          sweep.current = null;
          if (pull.dx || slide) setSlide(pull.dx ? { dx: !beside || incoming(pull.dx) ? pull.dx : pull.dx / 4 } : null);
          last.current = g;
          return;
        }
        v.x += g.x - l.x; v.y += g.y - l.y;
        if (g.d && l.d) zoomAt(g.d / l.d, g.x, g.y); else apply();
        if (v.s > 1 || pts.current.size > 1) { sweep.current = null; edge.current = { dx: 0, t: 0 }; if (slide) setSlide(null); }
        const w = sweep.current;
        if (w && beside) {  // the image follows the finger; with nothing on that side it gives a little, no more
          const dx = g.x - w.x, dy = g.y - w.y;
          if (slide || (Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(dy))) setSlide({ dx: incoming(dx) ? dx : dx / 4 });
        }
        last.current = g;
      }}
      onPointerUp={up} onPointerCancel={up}
      onClick={e => {
        rest.onClick?.(e);
        const d = down.current;
        if (!onSingleClick || !img.current || (e.target as Element).closest('[data-ztools], [data-nozoom]') || !d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > STILL) return;
        clearTimeout(single.current);
        if (e.detail === 1) single.current = setTimeout(onSingleClick, DBL_MS);
      }}>
      {own ? <div className={s.own} data-nozoom data-main>{own}</div> : show && video ? <video ref={img as unknown as React.Ref<HTMLVideoElement>} key={show} src={show} controls loop={play.loop} preload="auto"
        muted={!soundOn()} playsInline style={imgStyle} data-main
        controlsList="nofullscreen"  // the page's full screen keeps its own buttons and keys (the next picture...); the browser's would not
        onVolumeChange={e => keepSound(e.currentTarget)} onLoadedMetadata={() => { apply(); onImgLoad?.(); }} />
        : show && <img ref={img} src={show} referrerPolicy="no-referrer" alt={alt} draggable={false} style={imgStyle} data-main key={small ? light : undefined}
        onLoad={() => { setReady(light); apply(); onImgLoad?.(); if (slide?.taken && !slide.fade && slide.from !== show) landed(); }} />}
      {held != null && <span className={s.speed} role="status">{held}×</span>}
      {slide && slide.dx !== 0 && (() => {  // the neighbour, beside the image: the small picture at once, the full one over it
        const b = slide.taken ? slide.nb : incoming(slide.dx);
        return b && <div className={s.beside} data-side={slide.dx < 0 ? 'right' : 'left'} style={b.thumb ? { backgroundImage: `url("${b.thumb}")` } : undefined}>
          <img src={b.src} referrerPolicy="no-referrer" alt="" draggable={false} style={imgStyle} />
        </div>;
      })()}
      {!docked && children}
      {!docked && controls}
    </div>
  );
  if (!docked) return picture;
  return <div className={`${s.dock} ${className || ''}`}><div className={s.frame}>
    {children && <div className={s.top}>{children}</div>}{picture}{controls}
  </div></div>;
});
