// Painting a mask on a node's image (LoadImage): brush and eraser over the picture; Save makes a copy of the
// image whose painted part is transparent (what LoadImage reads as its mask) and puts it in the node.
import { useEffect, useRef, useState } from 'react';
import { Group } from '@mantine/core';
import { Button, Dialog, Segmented, Slider, toastError } from '../../ui';
import { uploadFile } from './actions';
import s from './Canvas.module.css';

export function MaskEditor({ src, name, opened, onClose, onSaved }: {
  src: string; name: string; opened: boolean; onClose: () => void; onSaved: (file: string) => void }) {
  const view = useRef<HTMLCanvasElement>(null), img = useRef<HTMLImageElement | null>(null), mask = useRef<HTMLCanvasElement | null>(null);
  const [size, setSize] = useState(40), [tool, setTool] = useState<'brush' | 'eraser'>('brush'), [busy, setBusy] = useState(false);
  const down = useRef(false), last = useRef<[number, number] | null>(null);

  const draw = () => {
    const c = view.current, i = img.current, m = mask.current;
    if (!c || !i || !m) return;
    const g = c.getContext('2d')!;
    g.clearRect(0, 0, c.width, c.height);
    g.drawImage(i, 0, 0);
    g.globalAlpha = 0.55;
    g.drawImage(m, 0, 0);
    g.globalAlpha = 1;
  };

  useEffect(() => {
    if (!opened) return;
    const i = new Image();
    i.crossOrigin = 'anonymous';
    i.onload = () => {
      img.current = i;
      const m = document.createElement('canvas');
      m.width = i.naturalWidth; m.height = i.naturalHeight;
      // the mask it has already (a transparent part) starts painted
      const t = document.createElement('canvas');
      t.width = m.width; t.height = m.height;
      const tg = t.getContext('2d')!;
      tg.drawImage(i, 0, 0);
      const d = tg.getImageData(0, 0, t.width, t.height), out = m.getContext('2d')!.createImageData(t.width, t.height);
      for (let p = 0; p < d.data.length; p += 4) if (d.data[p + 3] < 255) { out.data[p] = 255; out.data[p + 1] = 40; out.data[p + 2] = 40; out.data[p + 3] = 255 - d.data[p + 3]; }
      m.getContext('2d')!.putImageData(out, 0, 0);
      mask.current = m;
      if (view.current) { view.current.width = m.width; view.current.height = m.height; }
      draw();
    };
    i.onerror = () => toastError(new Error("Couldn't load the image"));
    i.src = src;
  }, [opened, src]);  // eslint-disable-line react-hooks/exhaustive-deps

  const at = (e: React.PointerEvent): [number, number] => {
    const r = view.current!.getBoundingClientRect();
    return [(e.clientX - r.left) * view.current!.width / r.width, (e.clientY - r.top) * view.current!.height / r.height];
  };
  const paint = (p: [number, number]) => {
    const g = mask.current?.getContext('2d');
    if (!g) return;
    const scale = view.current!.width / view.current!.getBoundingClientRect().width;
    g.globalCompositeOperation = tool === 'brush' ? 'source-over' : 'destination-out';
    g.strokeStyle = g.fillStyle = 'rgb(255,40,40)';
    g.lineWidth = size * scale; g.lineCap = 'round';
    g.beginPath();
    g.moveTo(...(last.current ?? p));
    g.lineTo(...p);
    g.stroke();
    last.current = p;
    draw();
  };

  const clear = () => { mask.current?.getContext('2d')!.clearRect(0, 0, mask.current.width, mask.current.height); draw(); };

  const save = async () => {
    const i = img.current, m = mask.current;
    if (!i || !m) return;
    setBusy(true);
    try {
      const c = document.createElement('canvas');
      c.width = m.width; c.height = m.height;
      const g = c.getContext('2d')!;
      g.drawImage(i, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height), md = m.getContext('2d')!.getImageData(0, 0, c.width, c.height);
      for (let p = 3; p < d.data.length; p += 4) d.data[p] = 255 - md.data[p];  // painted: transparent (the mask)
      g.putImageData(d, 0, 0);
      const blob = await new Promise<Blob>((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error('no image')), 'image/png'));
      const base = name.replace(/ \[\w+\]$/, '').split('/').pop()!.replace(/\.\w+$/, '');
      onSaved(await uploadFile(new File([blob], `${base}-mask.png`, { type: 'image/png' })));
      onClose();
    } catch (e) { toastError(e); }
    setBusy(false);
  };

  return <Dialog opened={opened} onClose={onClose} title="Mask" subtitle={name} size="90%">
    <Group gap="md" mb="sm">
      <Segmented<'brush' | 'eraser'> data={[['brush', 'Brush'], ['eraser', 'Eraser']]} value={tool} onChange={setTool} />
      <span className="muted">Size</span><Slider w={180} min={2} max={300} value={size} onChange={setSize} aria-label="Brush size" />
      <Button onClick={clear}>Clear</Button>
      <span style={{ flex: 1 }} />
      <Button onClick={onClose}>Cancel</Button>
      <Button tone="primary" loading={busy} onClick={save}>Save</Button>
    </Group>
    <div className={s.maskArea}>
      <canvas ref={view} className={s.maskCanvas} style={{ cursor: 'crosshair' }}
        onPointerDown={e => { down.current = true; last.current = null; (e.target as Element).setPointerCapture(e.pointerId); paint(at(e)); }}
        onPointerMove={e => { if (down.current) paint(at(e)); }}
        onPointerUp={() => { down.current = false; last.current = null; }} />
    </div>
  </Dialog>;
}
