// The website: a front page, and the documentation as plain pages. Everything is written to HTML here, once
// (npm run site), from the same docs/ the app shows; the pages need no script but the search box's (client.ts).
// Links are relative, so the site works wherever it is put: a domain, a folder of one, or opened from the disk's server.
import { renderToStaticMarkup } from 'react-dom/server';
import type { ReactNode } from 'react';
import { groups, imageUrl, type Page, pages, slug, target } from './docs';
import MarkdownView from '../src/ui/organisms/MarkdownView';
import { Front } from './Front';

export const REPO = 'https://github.com/devvir/comfyshelf';
export interface Built { path: string; html: string }
/** assets: the style sheet and the script, as the client's build named them. */
export interface Assets { css: string[]; js: string }

/** The way from a page back to the site's root: "../../" for docs/guide/index.html two folders down. */
const up = (path: string) => '../'.repeat(path.split('/').length - 1) || './';
const pathOf = (id: string) => `docs/${id}/index.html`;
const linkTo = (root: string, id: string, anchor = '') => `${root}docs/${id}/${anchor ? `#${anchor}` : ''}`;

/** The first paragraph, as words: what a search engine shows under the title. */
const summary = (p: Page) => (p.sections[0]?.text ?? '').split(/(?<=\.) /).reduce((a, x) => (a + ' ' + x).length < 158 ? `${a} ${x}`.trim() : a, '');

function document_(path: string, title: string, about: string, assets: Assets, body: ReactNode, kind: string): Built {
  const root = up(path);
  return { path, html: '<!doctype html>\n' + renderToStaticMarkup(<html lang="en">
    <head>
      <meta charSet="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>{title}</title><meta name="description" content={about} />
      <meta property="og:title" content={title} /><meta property="og:description" content={about} /><meta property="og:type" content="website" />
      <meta name="theme-color" content="#0f1216" /><link rel="icon" href={`${root}icons/favicon.png`} />
      {assets.css.map(f => <link key={f} rel="stylesheet" href={root + f} />)}
      <script type="module" src={root + assets.js} />
    </head>
    <body data-root={root} className={kind}>
      <a className="skip" href="#main">Skip to the content</a>
      <header className="top">
        <a className="brand" href={root}>Comfy<b>Shelf</b></a>
        <nav aria-label="Site"><a href={linkTo(root, 'guide/getting-started')} aria-current={kind === 'doc' ? 'true' : undefined}>Documentation</a><a href={REPO}>GitHub</a></nav>
        <div className="find" role="search"><input type="search" placeholder="Search the documentation" aria-label="Search the documentation" data-search /><div className="hits" data-hits hidden /></div>
      </header>
      {body}
      <footer className="bottom"><span>ComfyShelf is free software, under the MIT License.</span><a href={REPO}>Source code</a></footer>
    </body>
  </html>) };
}

function Doc({ page, root }: { page: Page; root: string }) {
  const order = groups.flatMap(g => g.pages), at = order.indexOf(page), prev = order[at - 1], next = order[at + 1];
  const headings = page.sections.filter(s => s.anchor);
  return <div className="docs">
    <details className="menu" open><summary>Pages</summary><nav aria-label="Documentation">{groups.map(g => <section key={g.title}><h2>{g.title}</h2>
      <ul>{g.pages.map(p => <li key={p.id}><a href={linkTo(root, p.id)} aria-current={p === page ? 'page' : undefined}>{p.title}</a></li>)}</ul></section>)}</nav></details>
    <main id="main"><h1>{page.title}</h1>
      <MarkdownView text={page.body} anchor={slug} image={src => { const u = imageUrl(src, page); return u && root + u; }} href={h => {
        const t = target(page.id, h);
        return !t ? `${REPO}/blob/main/${h.replace(/^(\.\.\/)+/, '')}` : 'web' in t ? t.web : linkTo(root, t.page, t.anchor);
      }} />
      <nav className="turn" aria-label="Next and previous page">
        {prev ? <a href={linkTo(root, prev.id)}><small>Previous</small>{prev.title}</a> : <span />}
        {next && <a className="next" href={linkTo(root, next.id)}><small>Next</small>{next.title}</a>}
      </nav>
    </main>
    {headings.length > 2 && <aside aria-label="On this page"><h2>On this page</h2><ul>{headings.map(h => <li key={h.anchor}><a href={`#${h.anchor}`}>{h.title}</a></li>)}</ul></aside>}
  </div>;
}

/** Every page of the site. */
export function build(assets: Assets): Built[] {
  const about = 'A web app around ComfyUI: one command installs it for your graphics card, a form makes images and videos, and a gallery keeps them.';
  return [
    document_('index.html', 'ComfyShelf: a friendlier way to run ComfyUI', about, assets, <Front docs={id => linkTo('./', id)} repo={REPO} />, 'front'),
    ...pages.map(p => { const path = pathOf(p.id); return document_(path, `${p.title} · ComfyShelf`, summary(p), assets, <Doc page={p} root={up(path)} />, 'doc'); }),
  ];
}
