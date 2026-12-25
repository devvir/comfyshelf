// Moving between cards with the arrows, by what is on screen (a stack is one cell: the arrows open it and walk
// through its cards, actions.ts): left/right in reading order, up/down to the
// nearest card in the row above or below. The compare table is read like text: each row holds lines (the
// first image of every cell, then the second ones...); left/right read along the lines, row by row; up/down
// down each column (a cell's images, then the next row's), column by column.

const GALLERY = '[data-gallery]', CARD = '[data-i]:not([inert] *)';  // the gallery behind a pinned stack is inert: not these
export const cardsShown = () => [...document.querySelectorAll<HTMLElement>(`${GALLERY} ${CARD}`)];
export const cardEl = (i: number) => document.querySelector<HTMLElement>(`${GALLERY} [data-i="${i}"]:not([inert] *)`);

/** A cell of the grid: a stack (every card of it, shown or not: data-cell holds their indexes), else the card. */
const cellEl = (card: HTMLElement) => card.closest<HTMLElement>('[data-cell]') ?? card;
const members = (cell: HTMLElement) => cell.dataset.cell ? cell.dataset.cell.split(',').map(Number) : [+cell.dataset.i!];

interface At { card: HTMLElement; r: number; c: number; k: number }
const inTable = (table: HTMLTableElement): At[] => [...table.rows].flatMap((tr, r) => [...tr.cells].flatMap((td, c) =>
  [...td.querySelectorAll<HTMLElement>('[data-i]')].map((card, k) => ({ card, r, c, k }))));
const across = (a: At, b: At) => a.r - b.r || a.k - b.k || a.c - b.c;

/** The page's cards in the order the right arrow walks them, by their index: a stack's one after the other, the
 * Matrix's along its lines. The gallery's own, also while a stack stands open over it. */
export function reading(): number[] {
  const own = document.querySelector<HTMLElement>('[data-gallery-view] > [data-gallery]'), table = own?.querySelector('table');
  const cards = table ? inTable(table).sort(across).map(x => x.card) : [...own?.querySelectorAll<HTMLElement>('[data-i]') ?? []];
  return [...new Set(cards.map(cellEl))].flatMap(members);
}

function inMatrix(cur: HTMLElement, dir: string): HTMLElement | null {
  const pos = inTable(cur.closest('table')!);
  const down = (a: At, b: At) => a.c - b.c || a.r - b.r || a.k - b.k;
  pos.sort(dir === 'left' || dir === 'right' ? across : down);
  const n = pos.findIndex(p => p.card === cur) + (dir === 'right' || dir === 'down' ? 1 : -1);
  return pos[n]?.card ?? null;
}

/** The card next to card i in a direction (i itself at an edge; the first card when i isn't shown). */
export function neighbour(i: number, dir: 'left' | 'right' | 'up' | 'down'): number {
  const cards = cardsShown(), cur = cards.find(c => +c.dataset.i! === i);
  if (!cur) return cards.length ? +cards[0].dataset.i! : -1;
  if (cur.closest('table')) return +(inMatrix(cur, dir) ?? cur).dataset.i!;
  if (dir === 'left' || dir === 'right') {
    const step = dir === 'right' ? 1 : -1, cell = members(cellEl(cur)), at = cell.indexOf(i) + step;
    if (cell[at] != null) return cell[at];  // inside a stack: its next card (it comes to the top)
    const next = cards[cards.indexOf(cur) + step];
    if (!next) return i;
    const into = members(cellEl(next));  // entered from the right: at its last card, so going back retraces the way
    return step > 0 ? into[0] : into[into.length - 1];
  }
  return +(inLine(cards, cur, dir) ?? cur).dataset.i!;
}

/** The nearest card in the row above or below (null: there is none). */
function inLine(cards: HTMLElement[], cur: HTMLElement, dir: 'up' | 'down'): HTMLElement | null {
  const a = cur.getBoundingClientRect(), ax = a.left + a.width / 2, isDown = dir === 'down';
  const cand = cards.map(c => ({ c, r: c.getBoundingClientRect() })).filter(({ r }) => isDown ? r.top >= a.bottom - 2 : r.bottom <= a.top + 2);
  if (!cand.length) return null;
  const edge = isDown ? Math.min(...cand.map(x => x.r.top)) : Math.max(...cand.map(x => x.r.bottom));
  const row = cand.filter(({ r }) => isDown ? r.top < edge + a.height / 2 : r.bottom > edge - a.height / 2);
  row.sort((p, q) => Math.abs(p.r.left + p.r.width / 2 - ax) - Math.abs(q.r.left + q.r.width / 2 - ax));
  return row[0].c;
}

/** The cell next to the one card i is in, in a direction: its element and its cards (null: there is none that way).
 * behind: among the gallery's own cells while a stack stands open over it (i: a card of that stack, by its place in
 * the page). */
export function cellBeyond(i: number, dir: 'left' | 'right' | 'up' | 'down', behind = false): { cell: HTMLElement; cards: number[] } | null {
  const cards = behind ? [...document.querySelectorAll<HTMLElement>(`${GALLERY}[inert] [data-i]`)] : cardsShown();
  const cur = cards.find(c => members(cellEl(c)).includes(i));
  if (!cur) return null;
  const next = cur.closest('table') ? inMatrix(cur, dir) : dir === 'left' || dir === 'right' ? cards[cards.indexOf(cur) + (dir === 'right' ? 1 : -1)] ?? null : inLine(cards, cur, dir);
  return next ? { cell: cellEl(next), cards: members(cellEl(next)) } : null;
}

/** The cards of the cell card i is in: a cell is picked whole. */
export function cellOf(i: number): number[] {
  const card = cardEl(i);
  return card ? members(cellEl(card)) : [i];
}

/** The cards of every cell in the rectangle between the cells of a and b: from one's row to the other's, from one's
 * column to the other's, and nothing outside it. In the Matrix the cells are the table's (rows and columns as
 * drawn: a cell's images all together); in the Grid, the cards as they sit on screen. */
export function rect(a: number, b: number): number[] {
  const A = cardEl(a), B = cardEl(b);
  if (!A || !B) return cellOf(b);
  const ta = A.closest('td'), tb = B.closest('td'), table = ta?.closest('table');
  if (ta && tb && table && tb.closest('table') === table) {
    const row = (td: HTMLTableCellElement) => (td.parentElement as HTMLTableRowElement).rowIndex;
    const [r0, r1] = [row(ta), row(tb)].sort((x, y) => x - y), [c0, c1] = [ta.cellIndex, tb.cellIndex].sort((x, y) => x - y);
    return [...table.rows].slice(r0, r1 + 1).flatMap(tr => [...tr.cells].filter(td => td.cellIndex >= c0 && td.cellIndex <= c1))
      .flatMap(td => [...new Set([...td.querySelectorAll<HTMLElement>(CARD)].map(cellEl))].flatMap(members));
  }
  const ra = cellEl(A).getBoundingClientRect(), rb = cellEl(B).getBoundingClientRect();
  const left = Math.min(ra.left, rb.left), right = Math.max(ra.right, rb.right), top = Math.min(ra.top, rb.top), bottom = Math.max(ra.bottom, rb.bottom);
  const cells = [...new Set(cardsShown().map(cellEl))];
  return cells.filter(c => {
    const r = c.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;  // by its middle: gaps and borders aside
    return x > left && x < right && y > top && y < bottom;
  }).flatMap(members);
}

/** The cards of every cell from a's to b's in reading order (row after row). */
export function line(a: number, b: number): number[] {
  const order = cardsShown(), p = order.findIndex(x => +x.dataset.i! === a), q = order.findIndex(x => +x.dataset.i! === b);
  if (p < 0 || q < 0) return cellOf(b);
  return [...new Set(order.slice(Math.min(p, q), Math.max(p, q) + 1).map(cellEl))].flatMap(members);
}

export const scrollToCard = (i: number) => cardEl(i)?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
