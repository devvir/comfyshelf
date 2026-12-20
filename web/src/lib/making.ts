// The gallery sorted by Generated, newest first: the cards still being made (running, queued) come before the
// finished ones, in each row (or the page), whatever time the server gave each.
/** The cards with those being made first, in each row's run of cards; each group keeps its order. */
export function makingFirst<T extends { making?: string | null; row_id?: string | null }>(items: T[]): T[] {
  const out: T[] = [];
  for (let i = 0; i < items.length;) {
    let j = i;
    while (j < items.length && items[j].row_id === items[i].row_id) j++;
    const run = items.slice(i, j);
    out.push(...run.filter(x => x.making), ...run.filter(x => !x.making));
    i = j;
  }
  return out;
}
