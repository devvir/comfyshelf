import { useEffect, useState } from 'react';

/**
 * One rendered frame. The picture shown stays until the next one has arrived, so moving the playhead never blanks the
 * view; a request made obsolete by a newer one is dropped, and none is made while the playhead is still moving.
 */
export function Frame({ src }: { src: string }) {
  const [shown, setShown] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    let current = true;
    const img = new Image();
    const spinner = setTimeout(() => current && setLoading(true), 150);  // only a wait that is felt gets a spinner
    img.onload = () => { if (current) { setShown(src); setLoading(false); } };
    img.onerror = () => current && setLoading(false);
    const ask = setTimeout(() => { img.src = src; }, 40);  // while scrubbing, only where the playhead rests is rendered
    return () => { current = false; clearTimeout(spinner); clearTimeout(ask); img.src = ''; };
  }, [src]);
  return (
    <>
      {shown && <img className="reel-frame" src={shown} alt="" draggable={false} />}
      {loading && <span className="reel-spinner reel-over" aria-label="Loading the frame" />}
    </>
  );
}
