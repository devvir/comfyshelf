/** What a clip shows inside its box: pictures of its source along it, or the shape of its sound. */
import { useEffect, useState } from 'react';
import { type Clip, colourOf, sourceAt } from '../model';
import { useEditor } from '../state/context';

const TILE = 80;  // pixels between pictures

export function Thumbs({ clip, width, rate }: { clip: Clip; width: number; rate: number }) {
  const e = useEditor();
  const plain = colourOf(clip.media);
  if (plain) return <div className="reel-thumbs" aria-hidden="true" style={{ background: plain.colour, opacity: plain.solid }} />;
  if (clip.facts.kind === 'audio') return null;
  const n = Math.max(1, Math.min(60, Math.ceil(width / TILE)));
  const tiles = Array.from({ length: n }, (_, i) => {
    const offset = Math.min(clip.length - 1, Math.floor((i * TILE * clip.length) / Math.max(width, 1)));
    // rounded to a tenth of a second, so neighbouring clips of one source share pictures
    const at = clip.facts.kind === 'image' ? 0 : Math.round(sourceAt(clip, offset, rate) * 10) / 10;
    return e.client.still(clip.media, at, 96);
  });
  return (
    <div className="reel-thumbs" aria-hidden="true">
      {tiles.map((src, i) => <img key={i} src={src} loading="lazy" decoding="async" alt="" draggable={false} style={{ left: i * TILE }} />)}
    </div>
  );
}

const PEAKS = new Map<string, Promise<number[]>>();
const PER_SECOND = 20;

export function Wave({ clip, width, rate }: { clip: Clip; width: number; rate: number }) {
  const e = useEditor();
  const [peaks, setPeaks] = useState<number[] | null>(null);
  useEffect(() => {
    if (!clip.facts.has_audio) return;
    const key = clip.media;
    if (!PEAKS.has(key)) PEAKS.set(key, e.client.peaks(key, PER_SECOND).catch(() => []));
    let live = true;
    void PEAKS.get(key)!.then((p) => live && setPeaks(p));
    return () => { live = false; };
  }, [clip.media, clip.facts.has_audio, e]);
  if (!peaks?.length || width < 4) return null;
  const columns = Math.min(Math.ceil(width / 2), 2000);
  const bars = Array.from({ length: columns }, (_, i) => {
    const t = sourceAt(clip, (i / columns) * clip.length, rate);
    return peaks[Math.min(peaks.length - 1, Math.max(0, Math.floor(t * PER_SECOND)))] ?? 0;
  });
  return (
    <svg className="reel-wave" viewBox={`0 0 ${columns} 100`} preserveAspectRatio="none" aria-hidden="true">
      <path d={bars.map((b, i) => `M${i} ${50 - b * 48}V${50 + b * 48}`).join('')} />
    </svg>
  );
}
