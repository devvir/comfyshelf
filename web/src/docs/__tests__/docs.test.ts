import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { groups, imageUrl, pageOf, pages, search, slug, target, withPages } from '..';

// with the pages our extensions bring (extensions/*/docs)
const root = `${import.meta.dirname}/../../../../extensions`, files = (d: string) => existsSync(d) ? readdirSync(d) : [];
withPages(readdirSync(root).flatMap(id => files(`${root}/${id}/docs`).filter(f => f.endsWith('.md')).map(f => ({ name: f.slice(0, -3), text: readFileSync(`${root}/${id}/docs/${f}`, 'utf8'),
  images: Object.fromEntries(files(`${root}/${id}/docs/images`).map(i => [i, `/${i}`])) }))));

describe('the documentation', () => {
  it('has its pages with a title, a group and an order, in menu groups', () => {
    expect(pages.length).toBeGreaterThan(10);
    for (const p of pages) expect([p.title, p.group, p.order]).not.toContain('');
    expect(groups[0].title).toBe('Start');
    expect(pageOf('guide/install')?.title).toBe('Installing and running');
  });

  it('opens the page and the heading a link names, from wherever it is written', () => {
    expect(target('guide/install', 'importing.md#importing-another-comfyshelf')).toEqual({ page: 'guide/importing', anchor: 'importing-another-comfyshelf' });
    expect(target('guide/install', '#the-gpu')).toEqual({ page: 'guide/install', anchor: 'the-gpu' });
    expect(target('guide/access', '../dev/extensions.md')).toEqual({ page: 'dev/extensions', anchor: '' });
    expect(target('dev/development', '../guide/')).toMatchObject({ page: pages.find(p => p.id.startsWith('guide/'))!.id });
    expect(target('guide/install', 'https://example.com/x')).toEqual({ web: 'https://example.com/x' });
    expect(target('guide/video', '../../extensions/movies/docs/movies.md#music')).toEqual({ page: 'guide/movies', anchor: 'music' });  // an extension's page, and back
    expect(target('guide/movies', '../../../docs/guide/video.md')).toEqual({ page: 'guide/video', anchor: '' });
    expect(target('guide/install', '../../app/prefs.py')).toBeNull();  // a file of the repository
  });

  it('has no link to a page or a heading that is not there', () => {
    const broken: string[] = [];
    for (const p of pages) {
      for (const [, href] of p.body.matchAll(/\]\(([^)\s]+)\)/g)) {
        if (/^(https?:|mailto:)/.test(href) || /\.(png|jpe?g|webp|gif)$/.test(href)) continue;
        const t = target(p.id, href);
        if (!t || 'web' in t) { if (!/\.\.\/\.\.\//.test(href)) broken.push(`${p.id}: ${href}`); continue; }
        const to = pageOf(t.page)!;
        if (t.anchor && !to.body.split('\n').some(l => /^#{2,4} /.test(l) && slug(l.replace(/^#+ /, '')) === t.anchor)) broken.push(`${p.id}: ${href}`);
      }
    }
    expect(broken).toEqual([]);
  });

  it('shows every picture a page names', () => {
    for (const p of pages) for (const [, src] of p.body.matchAll(/!\[[^\]]*\]\(([^)]+)\)/g)) expect(imageUrl(src, p), `${p.id}: ${src}`).toBeTruthy();
  });

  it('finds the sections that have every word, with the words around them', () => {
    const hits = search('model folders');
    expect(hits[0].section.title.toLowerCase()).toContain('model folders');
    expect(search('zzzqqq nothing')).toEqual([]);
  });
});
