// What follows the cursor while dragging (onto ComfyUI's canvas, or within the app): a small chip beside the
// pointer, so the drop target stays visible. With an image: its miniature; with a label: the label.

const SIZE = 48;

export function dragGhost(e: React.DragEvent, { img, label }: { img?: HTMLImageElement | null; label?: string }) {
  const g = document.createElement('div');
  Object.assign(g.style, {
    position: 'fixed', top: '-300px', left: '0', display: 'flex', alignItems: 'center', gap: '6px', padding: '3px',
    borderRadius: '6px', background: 'var(--cs-acc)', color: '#111', font: '600 12px system-ui, sans-serif',
  });
  if (img?.complete && img.naturalWidth) {  // drawn now, from the loaded image: a copied <img> could still be blank
    const k = SIZE / Math.max(img.naturalWidth, img.naturalHeight), w = Math.round(img.naturalWidth * k), h = Math.round(img.naturalHeight * k);
    const c = document.createElement('canvas'), dpr = devicePixelRatio || 1;
    c.width = w * dpr; c.height = h * dpr;
    Object.assign(c.style, { width: `${w}px`, height: `${h}px`, borderRadius: '4px', display: 'block' });
    c.getContext('2d')?.drawImage(img, 0, 0, c.width, c.height);
    g.append(c);
  }
  if (label) { const t = document.createElement('span'); t.textContent = label; t.style.padding = '0 6px'; g.append(t); }
  document.body.append(g);
  e.dataTransfer.setDragImage(g, -14, -10);
  setTimeout(() => g.remove());
}
