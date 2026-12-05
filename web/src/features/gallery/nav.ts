// Moving between cards with the arrows, by what is on screen: left/right in reading order, up/down to the
// nearest card in the row above or below. The compare table is read like text: each row holds lines (the
// first image of every cell, then the second ones...); left/right read along the lines, row by row; up/down
// down each column (a cell's images, then the next row's), column by column.

const GALLERY = '[data-gallery]', CARD = '[data-i]:not([inert] *)';  // the gallery behind a pinned stack is inert: not these
export const cardsShown = () => [...document.querySelectorAll<HTMLElement>(`${GALLERY} ${CARD}`)];
export const cardEl = (i: number) => document.querySelector<HTMLElement>(`${GALLERY} [data-i="${i}"]:not([inert] *)`);

function inMatrix(cur: HTMLElement, dir: string): number {
  const pos: { card: HTMLElement; r: number; c: number; k: number }[] = [];
  const table = cur.closest('table')!;
  [...table.rows].forEach((tr, r) => [...tr.cells].forEach((td, c) =>
    td.querySelectorAll<HTMLElement>('[data-i]').forEach((card, k) => pos.push({ card, r, c, k }))));
  const across = (a: typeof pos[0], b: typeof pos[0]) => a.r - b.r || a.k - b.k || a.c - b.c;
  const down = (a: typeof pos[0], b: typeof pos[0]) => a.c - b.c || a.r - b.r || a.k - b.k;
  pos.sort(dir === 'left' || dir === 'right' ? across : down);
  const n = pos.findIndex(p => p.card === cur) + (dir === 'right' || dir === 'down' ? 1 : -1);
  return +(pos[n] || pos.find(p => p.card === cur)!).card.dataset.i!;
}

/** The card next to card i in a direction (i itself at an edge; the first card when i isn't shown). */
export function neighbour(i: number, dir: 'left' | 'right' | 'up' | 'down'): number {
  const cards = cardsShown(), cur = cards.find(c => +c.dataset.i! === i);
  if (!cur) return cards.length ? +cards[0].dataset.i! : -1;
  if (cur.closest('table')) return inMatrix(cur, dir);
  if (dir === 'left' || dir === 'right') {
    const k = cards.indexOf(cur) + (dir === 'right' ? 1 : -1);
    return cards[k] ? +cards[k].dataset.i! : i;
  }
  const a = cur.getBoundingClientRect(), ax = a.left + a.width / 2, isDown = dir === 'down';
  const cand = cards.map(c => ({ c, r: c.getBoundingClientRect() })).filter(({ r }) => isDown ? r.top >= a.bottom - 2 : r.bottom <= a.top + 2);
  if (!cand.length) return i;
  const edge = isDown ? Math.min(...cand.map(x => x.r.top)) : Math.max(...cand.map(x => x.r.bottom));
  const row = cand.filter(({ r }) => isDown ? r.top < edge + a.height / 2 : r.bottom > edge - a.height / 2);
  row.sort((p, q) => Math.abs(p.r.left + p.r.width / 2 - ax) - Math.abs(q.r.left + q.r.width / 2 - ax));
  return +row[0].c.dataset.i!;
}

/** The card indexes from a to b, in the order shown. */
export function range(a: number, b: number): number[] {
  const order = cardsShown().map(x => +x.dataset.i!), p = order.indexOf(a), q = order.indexOf(b);
  return p < 0 || q < 0 ? [b] : order.slice(Math.min(p, q), Math.max(p, q) + 1);
}

export const scrollToCard = (i: number) => cardEl(i)?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
