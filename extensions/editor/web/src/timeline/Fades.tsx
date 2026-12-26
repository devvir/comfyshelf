import { type PointerEvent as ReactPointerEvent, useState } from 'react';
import type { Clip } from '../model';
import { setFade } from '../state/commands';
import { useEditor } from '../state/context';
import { fadeOf } from '../state/selectors';

const ROOM = 48;  // a clip narrower than this has no place for the handles

/** How the clip fades in and out, drawn over its corners, and a handle at each top corner to drag it longer. */
export function Fades({ clip, width, ppf, rate, selected }: { clip: Clip; width: number; ppf: number; rate: number; selected: boolean }) {
  const e = useEditor();
  const [drag, setDrag] = useState<{ side: 'fade_in' | 'fade_out'; x: number; from: number; now: number } | null>(null);
  const params = fadeOf(clip)?.params;
  const kept = { fade_in: Number(params?.fade_in ?? 0), fade_out: Number(params?.fade_out ?? 0) };
  const now = drag ? { ...kept, [drag.side]: drag.now } : kept;
  const px = (s: number) => Math.min(width, s * rate * ppf);
  const handle = (side: 'fade_in' | 'fade_out') => {
    const start = side === 'fade_in';
    return (
      <span key={side} className="reel-fade" data-side={side} style={start ? { left: px(now[side]) } : { right: px(now[side]) }} data-tip={start ? 'Fade in' : 'Fade out'} role="presentation"
        onPointerDown={(ev) => {
          if (ev.button !== 0) return;
          ev.stopPropagation();
          ev.currentTarget.setPointerCapture(ev.pointerId);
          setDrag({ side, x: ev.clientX, from: kept[side], now: kept[side] });
        }}
        onPointerMove={(ev: ReactPointerEvent) => {
          ev.stopPropagation();
          if (!drag) return;
          const most = Math.max(0, clip.length / rate - kept[start ? 'fade_out' : 'fade_in']);  // the two never meet
          const to = drag.from + ((ev.clientX - drag.x) * (start ? 1 : -1)) / ppf / rate;
          setDrag({ ...drag, now: Math.round(Math.min(most, 60, Math.max(0, to)) * 10) / 10 });
        }}
        onPointerUp={(ev) => { ev.stopPropagation(); if (drag && drag.now !== drag.from) setFade(e, clip.id, side, drag.now); setDrag(null); }}
        onPointerCancel={() => setDrag(null)} />
    );
  };
  return (
    <>
      {(now.fade_in > 0 || now.fade_out > 0) && <svg className="reel-fades" aria-hidden="true">
        {now.fade_in > 0 && <polygon points={`0,0 ${px(now.fade_in)},0 0,200`} />}
        {now.fade_out > 0 && <polygon points={`${width},0 ${width - px(now.fade_out)},0 ${width},200`} />}
      </svg>}
      {(selected || drag) && width >= ROOM && (['fade_in', 'fade_out'] as const).map(handle)}
    </>
  );
}
