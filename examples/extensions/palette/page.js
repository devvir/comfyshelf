// Palette's look: the colour type's filter (a swatch per colour the images have, picked like the sidebar's chips)
// and its editor (the browser's colour picker). Built from window.ComfyShelf: the app's React and components.
const { React, api } = window.ComfyShelf;
const h = React.createElement;

function Swatches({ a, facet }) {
  const picked = api.usePicked(a.key);
  const toggle = v => api.setPicked(a.key, picked.includes(v) ? picked.filter(x => x !== v) : [...picked, v]);
  if (!facet.items.length) return null;
  return h('section', null,
    h('h3', { className: api.css.h }, a.label),
    h('div', { className: api.css.chips, 'data-list': a.key }, facet.items.map(o => h('button', {
      key: o.value, type: 'button', title: `${o.value} · ${o.count}`, 'aria-label': `${a.label} ${o.value}`, 'aria-pressed': picked.includes(o.value),
      onClick: () => toggle(o.value),
      style: { width: 26, height: 26, borderRadius: 6, background: o.value, cursor: 'pointer',
               border: picked.includes(o.value) ? '2px solid var(--cs-acc)' : '1px solid var(--cs-line)' },
    }))));
}

function Picker({ a, value, onChange }) {
  return h('input', { type: 'color', 'aria-label': a.label, value: value || '#808080', onChange: e => onChange(e.currentTarget.value) });
}

export const ui = { type: 'colour', Filter: Swatches, Editor: Picker, text: v => v || 'none' };
