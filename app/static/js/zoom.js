// Zoom and pan for the image inside a box: wheel / trackpad pinch, touch pinch, drag to pan,
// and −, +, reset buttons in the top right corner (shown on hover).
// State lives on the box, so swapping the image's src keeps the view (live preview).
const MAX = 8, STEP = 1.5;

export function zoomable(box) {
  if (box._zoom) return box._zoom;
  const z = { s: 1, x: 0, y: 0 };
  box.classList.add('zoomable');
  box.insertAdjacentHTML('beforeend', `<div class="ztools"><button data-z="out" title="Zoom out (−)" aria-label="Zoom out">−</button><span class="zpct">1×</span><button data-z="in" title="Zoom in (+)" aria-label="Zoom in">+</button><button data-z="reset" title="Reset (0)">Reset</button></div>`);
  const img = () => box.querySelector('img');
  const pct = box.querySelector('.zpct');

  // the image's layout box on screen, without the transform (transform-origin is its top left corner)
  function base(i) {
    const c = box.getBoundingClientRect();
    return { left: c.left + box.clientLeft + i.offsetLeft, top: c.top + box.clientTop + i.offsetTop, w: i.offsetWidth, h: i.offsetHeight };
  }
  // smaller than the box: centred; larger: no empty space at the edges
  function clampPan(i) {
    const c = box.getBoundingClientRect(), b = base(i);
    const fit = (t, off, size, room) => size <= room ? (room - size) / 2 - off : Math.min(-off, Math.max(room - size - off, t));
    z.x = fit(z.x, b.left - c.left, b.w * z.s, c.width);
    z.y = fit(z.y, b.top - c.top, b.h * z.s, c.height);
  }
  function apply() {
    const i = img(); if (!i) return;
    if (z.s <= 1) { z.s = 1; z.x = 0; z.y = 0; } else clampPan(i);
    i.style.transform = z.s === 1 ? '' : `translate(${z.x}px,${z.y}px) scale(${z.s})`;
    pct.textContent = (z.s < 10 ? z.s.toFixed(1).replace(/\.0$/, '') : Math.round(z.s)) + '×';
    box.classList.toggle('zoomed', z.s > 1);
  }
  function zoomAt(k, cx, cy) {
    const i = img(); if (!i) return;
    const b = base(i), s = Math.max(1, Math.min(MAX, z.s * k)), kk = s / z.s;
    const px = cx - b.left, py = cy - b.top;  // keep the point under the cursor in place
    z.x = px - (px - z.x) * kk; z.y = py - (py - z.y) * kk; z.s = s;
    apply();
  }
  const center = k => { const c = box.getBoundingClientRect(); zoomAt(k, c.left + c.width / 2, c.top + c.height / 2); };
  const api = { in: () => center(STEP), out: () => center(1 / STEP), reset: () => { z.s = 1; apply(); }, apply };

  box.querySelector('.ztools').addEventListener('click', e => { const b = e.target.closest('[data-z]'); if (b) api[b.dataset.z](); });
  box.querySelector('.ztools').addEventListener('dblclick', e => e.stopPropagation());  // fast clicks on + aren't a double-click on the image
  box.addEventListener('wheel', e => {
    if (!img()) return;
    e.preventDefault();
    const dy = e.deltaY * (e.deltaMode === 1 ? 16 : 1);
    zoomAt(Math.exp(-dy * (e.ctrlKey ? 0.01 : 0.0015)), e.clientX, e.clientY);  // ctrlKey: trackpad pinch
  }, { passive: false });

  // pointers: one drags (when zoomed), two pinch
  const pts = new Map();
  let last = null;
  const gesture = () => {
    const p = [...pts.values()];
    if (p.length < 2) return p[0] ? { x: p[0].x, y: p[0].y } : null;
    return { x: (p[0].x + p[1].x) / 2, y: (p[0].y + p[1].y) / 2, d: Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) };
  };
  box.addEventListener('pointerdown', e => {
    if (!img() || e.target.closest('.ztools, .nav, .grip') || (e.pointerType === 'mouse' && e.button !== 0)) return;
    if (z.s === 1 && e.pointerType === 'mouse') return;  // nothing to pan; leaves clicks and double-clicks alone
    e.preventDefault();  // no native image drag
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    box.setPointerCapture(e.pointerId);
    box.classList.add('panning');
    last = gesture();
  });
  box.addEventListener('pointermove', e => {
    if (!pts.has(e.pointerId)) return;
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const g = gesture();
    z.x += g.x - last.x; z.y += g.y - last.y;
    if (g.d && last.d) zoomAt(g.d / last.d, g.x, g.y); else apply();
    last = g;
  });
  const up = e => { if (!pts.delete(e.pointerId)) return; last = gesture(); if (!pts.size) box.classList.remove('panning'); };
  box.addEventListener('pointerup', up);
  box.addEventListener('pointercancel', up);
  new ResizeObserver(apply).observe(box);  // panel or preview resized

  return box._zoom = api;
}
