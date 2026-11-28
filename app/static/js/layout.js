// Resizable panels (sidebar, side panel and its details column, live preview), remembered.
import { $, clamp } from './util.js';
import { st, save } from './state.js';

function resizable(handle, get, set, reset, sign) {  // sign: +1 when dragging right makes it wider, -1 when dragging left does
  handle.addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId); handle.classList.add('drag');
    const x0 = e.clientX, w0 = get();
    const mv = ev => set(w0 + sign * (ev.clientX - x0));
    const up = () => { handle.removeEventListener('pointermove', mv); handle.removeEventListener('pointerup', up); handle.removeEventListener('pointercancel', up); handle.classList.remove('drag'); save(); };
    handle.addEventListener('pointermove', mv); handle.addEventListener('pointerup', up); handle.addEventListener('pointercancel', up);
  });
  handle.addEventListener('dblclick', () => { set(reset); save(); });
  handle.addEventListener('keydown', e => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    e.preventDefault(); e.stopPropagation();
    set(get() + sign * (e.key === 'ArrowRight' ? 20 : -20)); save();
  });
}
const setSide = w => { st.side = clamp(w, 200, 720); $('#main').style.setProperty('--side', st.side + 'px'); };
const setMw = w => { st.mw = clamp(w, 240, Math.min(st.dw, innerWidth) - 240); $('#detail').style.setProperty('--mw', st.mw + 'px'); };
const setDw = w => { st.dw = clamp(w, 560, innerWidth); $('#detail').style.setProperty('--dw', st.dw + 'px'); setMw(st.mw); };
const setPvw = w => { st.pvw = clamp(w, 200, Math.min(1400, innerWidth - 32)); $('#pv').style.setProperty('--pvw', st.pvw + 'px'); };

// the side panel is redrawn per image, so its handles are bound each time
export function bindDetailHandles() {
  resizable($('#detail .edge'), () => $('#detail').offsetWidth, setDw, 980, -1);
  resizable($('#detail .split'), () => $('#detail .meta').offsetWidth, setMw, 340, -1);
}

// the live preview sits left of the side panel while it is open, so it never covers its buttons
function dockLeftOfDetail() {
  const open = $('#detail').classList.contains('open') && innerWidth > 800;
  document.documentElement.style.setProperty('--dright', open ? $('#detail').offsetWidth + 'px' : '0px');
}

export function initLayout() {
  setSide(st.side); setDw(st.dw); setPvw(st.pvw);
  resizable($('#resizer'), () => st.side, setSide, 300, 1);
  resizable($('#pv .grip'), () => $('#pv').offsetWidth, setPvw, 300, -1);
  addEventListener('resize', () => { setDw(st.dw); setPvw(st.pvw); dockLeftOfDetail(); });
  new MutationObserver(dockLeftOfDetail).observe($('#detail'), { attributes: true, attributeFilter: ['class', 'style'] });
}
