// Documentation (opened from the menu): the documentation (docs/), a menu of its pages by group, a search over every page, and links that
// open the page they name. Where you are is the ui store's doc (page#heading), so Back and a bookmark return there.
import { useEffect, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { groups, imageUrl, pageOf, pages, search, slug, target, withPages } from '../../docs';
import { useExtensions, type Extension } from '../../extension/run';
import { useUi } from '../../store/ui';
import { Hint, Markdown, NavLayout, TextField } from '../../ui';
import s from './Help.module.css';

const FIRST = pages[0]?.id ?? '';
/** The pages of the extensions that are on, put among ComfyShelf's. */
async function theirs(list: Extension[]) {
  const name = (url: string) => url.split('?')[0].split('/').pop()!;
  const all = await Promise.all(list.map(async e => {
    const images = Object.fromEntries(e.docs.filter(u => !name(u).endsWith('.md')).map(u => [name(u), u]));
    return Promise.all(e.docs.filter(u => name(u).endsWith('.md')).map(async u => ({ name: name(u).replace(/\.md$/, ''), text: await (await fetch(u)).text(), images })));
  }));
  withPages(all.flat());
  return all.flat().length;
}
const open = (doc: string) => useUi.getState().set({ doc, docq: '' });

export default function HelpView() {
  const list = useExtensions();
  useQuery({ queryKey: ['extension-docs', list?.flatMap(e => e.docs)], enabled: !!list, queryFn: () => theirs(list!), staleTime: Infinity });
  const doc = useUi(u => u.doc), q = useUi(u => u.docq), set = useUi(u => u.set);
  const [id, anchor = ''] = doc.split('#');
  const page = pageOf(id) ?? pageOf(FIRST);
  const body = useRef<HTMLDivElement>(null);
  const hits = q.trim() ? search(q) : null;

  useEffect(() => {  // a heading asked for: scrolled to; a new page: from its top
    const box = body.current;
    if (!box || hits) return;
    const el = anchor ? box.querySelector(`[id="${CSS.escape(anchor)}"]`) : null;
    if (el) el.scrollIntoView({ block: 'start' }); else box.scrollTop = 0;
  }, [page?.id, anchor, hits]);

  const nav = groups.map(g => ({ title: g.title, items: g.pages.map(p => ({ key: p.id, label: p.title })) }));
  const find = <TextField size="xs" type="search" data-find="help" aria-label="Search help" placeholder="Search help" value={q}
    onChange={v => set({ docq: v })} />;
  return <NavLayout groups={nav} value={hits ? '' : page?.id ?? ''} onChange={open} top={find}>
    <div ref={body} className={s.body}>
      {hits ? <div className={s.hits}>
        {hits.length ? hits.map(h => <button key={h.page.id + h.section.anchor} type="button" className={s.hit}
          onClick={() => open(h.page.id + (h.section.anchor ? '#' + h.section.anchor : ''))}>
          <span className={s.where}>{h.page.title}{h.section.title && <> › {h.section.title}</>}</span>
          <span className={s.snippet}>{h.snippet}</span>
        </button>) : <Hint>No page has these words.</Hint>}
      </div> : page && <article className={s.page}>
        <h1 className={s.title}>{page.title}</h1>
        <Markdown text={page.body} anchor={slug} image={src => imageUrl(src, page)} onLink={href => {
          const t = target(page.id, href);
          if (!t) return () => {};  // a file of the repository: nothing to open here
          return 'web' in t ? null : () => open(t.page + (t.anchor ? '#' + t.anchor : ''));
        }} />
      </article>}
    </div>
  </NavLayout>;
}
