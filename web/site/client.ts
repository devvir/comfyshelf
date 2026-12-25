// What the website's pages do: the search box over the documentation (its text is fetched the first time the box is
// used), the Copy buttons, and the menu of pages closed on a phone.
import './site.css';
import type { Hit } from '../src/docs';

const root = document.body.dataset.root ?? './';
const box = document.querySelector<HTMLInputElement>('[data-search]')!, list = document.querySelector<HTMLElement>('[data-hits]')!;
let docs: Promise<typeof import('../src/docs')> | null = null;
const read = () => docs ??= import('../src/docs');

function row(h: Hit): HTMLElement {
  const a = document.createElement('a'), where = document.createElement('b'), words = document.createElement('span');
  a.href = `${root}docs/${h.page.id}/${h.section.anchor ? `#${h.section.anchor}` : ''}`;
  where.textContent = h.page.title + (h.section.title ? ` › ${h.section.title}` : '');
  words.textContent = h.snippet;
  a.append(where, words);
  return a;
}
async function look() {
  const q = box.value;
  if (!q.trim()) { list.hidden = true; return; }
  const { search } = await read();
  if (q !== box.value) return;  // typed on meanwhile
  const hits = search(q, 12);
  const none = document.createElement('p');
  none.textContent = 'No page has these words.';
  list.replaceChildren(...(hits.length ? hits.map(row) : [none]));
  list.hidden = false;
}
box.addEventListener('focus', () => void read(), { once: true });
box.addEventListener('input', () => void look());
box.addEventListener('focus', () => void look());
document.addEventListener('pointerdown', e => { if (!(e.target as Element).closest('.find')) list.hidden = true; });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { list.hidden = true; return; }
  if (e.key === '/' && !(e.target as Element).closest('input, textarea')) { e.preventDefault(); box.focus(); return; }
  if (!(e.target as Element).closest('.find') || (e.key !== 'ArrowDown' && e.key !== 'ArrowUp')) return;
  const all = [box, ...list.querySelectorAll<HTMLElement>('a')], at = all.indexOf(document.activeElement as HTMLElement);
  e.preventDefault();
  all[Math.max(0, Math.min(all.length - 1, at + (e.key === 'ArrowDown' ? 1 : -1)))]?.focus();
});

for (const b of document.querySelectorAll<HTMLButtonElement>('[data-copy]')) b.addEventListener('click', () => {
  void navigator.clipboard.writeText(b.dataset.copy!).then(() => { b.textContent = 'Copied'; setTimeout(() => { b.textContent = 'Copy'; }, 1600); });
});
if (matchMedia('(max-width: 900px)').matches) document.querySelector('.menu')?.removeAttribute('open');
