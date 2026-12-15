// Matching what is typed against names and text, the same way in every list and search of the page (the server's
// searches: app/matching.py).
//
// Every word typed must match, in any order. A word matches where it is in the text; one with "/" matches the parts
// of a path in order, each anywhere in its part and parts skipped between them, so "out/dre" finds
// "outdoors/dresses" (and "outdoors/summer/dresses"). Lists of names also take a word whose letters are in the name
// in order ("odrs"), after every closer match.

export const fold = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

const BOUNDARY = /[\s/_\-.,:]/;
const pathRe = new Map<string, RegExp>();
function path(w: string): RegExp {
  let r = pathRe.get(w);
  if (!r) {
    r = new RegExp(w.split('/').map(p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('\\S*/\\S*'));
    if (pathRe.size > 200) pathRe.clear();
    pathRe.set(w, r);
  }
  return r;
}
const inOrder = (w: string, t: string) => { let i = 0; for (const ch of t) if (ch === w[i] && ++i === w.length) return true; return false; };

/** How well one word matches a text (both folded): 0 the whole text, 1 its start, 2 a word's start, 3 inside a
 *  word, 4 the parts of a path, 5 letters in order (loose); null: not at all. */
function wordRank(w: string, t: string, loose: boolean): number | null {
  if (t === w) return 0;
  if (t.startsWith(w)) return 1;
  let at = t.indexOf(w);
  if (at >= 0) {
    for (; at >= 0; at = t.indexOf(w, at + 1)) if (BOUNDARY.test(t[at - 1] ?? ' ')) return 2;
    return 3;
  }
  if (w.includes('/') && path(w).test(t)) return 4;
  return loose && w.length >= 3 && !w.includes('/') && inOrder(w, t) ? 5 : null;
}

/** How well a query matches a text: the worst of its words (lower is better); null when a word does not match.
 *  loose: also letters in order (lists of names, ranked after everything else). */
export function rank(q: string, text: string, loose = false): number | null {
  const words = fold(q).trim().split(/\s+/).filter(Boolean), t = fold(text);
  let worst = 0;
  for (const w of words) {
    const r = wordRank(w, t, loose);
    if (r == null) return null;
    worst = Math.max(worst, r);
  }
  return worst;
}

/** Every word typed matches one of the texts together (the Tools search, a list's own search). */
export function matches(q: string, ...texts: (string | null | undefined)[]): boolean {
  return !q.trim() || rank(q, texts.filter(Boolean).join(' ')) != null;
}
