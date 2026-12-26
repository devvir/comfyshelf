// The documentation (docs/ at the top of the repository): its pages, their menu, links between them, and search.
// Plain data, no React and nothing of the app, so the website can use it as it is. A page is a Markdown file with
// front matter (title, group, order); a new page is a new file and shows up here by itself.

export interface Section { anchor: string; title: string; text: string }
export interface Page {
  /** Its path under docs/ without .md: guide/install. */
  id: string;
  title: string;
  group: string;
  order: number;
  /** The Markdown after the front matter, without the title line. */
  body: string;
  /** The page cut at its ## and ### headings; the first is the text before them (anchor ''). */
  sections: Section[];
  /** Its own pictures, by their names: an extension's page has them beside it. */
  images?: Record<string, string>;
}
export interface Group { title: string; pages: Page[] }

const files = import.meta.glob<string>('../../../docs/**/*.md', { query: '?raw', import: 'default', eager: true });
const images = import.meta.glob<string>('../../../docs/images/*', { query: '?url', import: 'default', eager: true });
const ROOT = '../../../docs/';

/** A heading's anchor, as GitHub makes it: lower case, spaces to dashes, punctuation dropped. */
export const slug = (title: string) => title.toLowerCase().replace(/[`*_]/g, '').replace(/[^\p{L}\p{N} -]/gu, '').trim().replace(/ /g, '-');

/** Markdown as words: no marks, links as their text. */
export const plain = (md: string) => md
  .replace(/```[\s\S]*?```/g, ' ').replace(/!\[[^\]]*\]\([^)]*\)/g, ' ').replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
  .replace(/[`*_>#|]/g, ' ').replace(/^-{3,}$/gm, ' ').replace(/\s+/g, ' ').trim();

function parse(id: string, raw: string): Page | null {
  const m = raw.match(/^---\n([\s\S]*?)\n---\n/);
  if (!m) return null;  // not a page of the guide (a contents file)
  const meta = Object.fromEntries(m[1].split('\n').map(l => l.split(/:\s*/, 2)).filter(p => p.length === 2)) as Record<string, string>;
  const body = raw.slice(m[0].length).replace(/^\s*# .*\n/, '').trim();
  const sections: Section[] = [];
  let cur: Section = { anchor: '', title: '', text: '' }, fence = false;
  for (const line of body.split('\n')) {
    if (line.startsWith('```')) fence = !fence;
    const h = !fence && line.match(/^#{2,3} (.*)/);
    if (h) { sections.push(cur); cur = { anchor: slug(h[1]), title: h[1].trim(), text: '' }; continue; }
    cur.text += line + '\n';
  }
  sections.push(cur);
  return { id, title: meta.title || id, group: meta.group || 'Guide', order: Number(meta.order) || 0, body,
    sections: sections.map(s => ({ ...s, text: plain(s.text) })).filter(s => s.title || s.text) };
}

const own = Object.entries(files).map(([p, raw]) => parse(p.slice(ROOT.length).replace(/\.md$/, ''), raw)).filter((p): p is Page => !!p);
export let pages: Page[] = [];
/** The pages by their group, in the groups' order (the order of their first page). */
export let groups: Group[] = [];

/** ComfyShelf's pages, with these of the extensions there are (by name: movies is guide/movies) in their places. */
export function withPages(theirs: { name: string; text: string; images: Record<string, string> }[]) {
  const more = theirs.flatMap(t => { const p = parse(`guide/${t.name}`, t.text); return p ? [{ ...p, images: t.images }] : []; });
  pages = [...own, ...more.filter(p => !own.some(o => o.id === p.id))].sort((a, b) => a.order - b.order || a.title.localeCompare(b.title));
  groups = pages.reduce<Group[]>((out, p) => {
    const g = out.find(x => x.title === p.group);
    if (g) g.pages.push(p); else out.push({ title: p.group, pages: [p] });
    return out;
  }, []);
}
withPages([]);

export const pageOf = (id: string): Page | undefined => pages.find(p => p.id === id);

/** Where a link in a page goes: another page (and a heading in it), an address on the web, or nowhere (a file of
 * the repository, which a reader of the guide has not got). */
export type Target = { page: string; anchor: string } | { web: string } | null;
export function target(from: string, href: string): Target {
  if (/^(https?:|mailto:)/.test(href)) return { web: href };
  const [path, anchor = ''] = href.split('#');
  if (!path) return { page: from, anchor };
  // between ComfyShelf's docs/ and an extension's (../../../docs/guide/video.md, ../../extensions/movies/docs/movies.md)
  const across = /(?:^|\/)docs\/(.+?)(?:\.md)?$/.exec(path)?.[1], there = across && [across, `guide/${across}`].find(id => pageOf(id));
  if (there) return { page: there, anchor };
  const parts = from.split('/').slice(0, -1);
  for (const seg of path.replace(/\/$/, '').split('/')) {
    if (seg === '..') parts.pop(); else if (seg !== '.') parts.push(seg);
  }
  const id = parts.join('/').replace(/\.md$/, '');
  if (pageOf(id)) return { page: id, anchor };
  const first = pages.find(p => p.id.startsWith(id + '/'));  // a folder: its first page
  return first ? { page: first.id, anchor } : null;
}

/** An image of docs/images/ by the path a page wrote (../images/gallery.png), or of an extension's page. */
export const imageUrl = (src: string, from?: Page): string | undefined => { const name = src.split('/').pop()!; return from?.images?.[name] ?? images[ROOT + 'images/' + name]; };

export interface Hit { page: Page; section: Section; snippet: string }

/** The sections that have every word asked for, a title's match first; a snippet around the first word. */
export function search(q: string, limit = 30): Hit[] {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const hits: (Hit & { score: number })[] = [];
  for (const page of pages) for (const section of page.sections) {
    const head = `${page.title} ${section.title}`.toLowerCase(), text = section.text.toLowerCase();
    if (!words.every(w => head.includes(w) || text.includes(w))) continue;
    const score = words.filter(w => section.title.toLowerCase().includes(w)).length * 2 + words.filter(w => head.includes(w)).length;
    const at = Math.max(0, Math.min(...words.map(w => { const i = text.indexOf(w); return i < 0 ? Infinity : i; })));
    const from = Number.isFinite(at) ? Math.max(0, section.text.lastIndexOf(' ', Math.max(0, at - 60)) + 1) : 0;
    const snippet = (from ? '… ' : '') + section.text.slice(from, from + 180).trim() + (section.text.length > from + 180 ? ' …' : '');
    hits.push({ page, section, snippet, score });
  }
  return hits.sort((a, b) => b.score - a.score).slice(0, limit);
}
