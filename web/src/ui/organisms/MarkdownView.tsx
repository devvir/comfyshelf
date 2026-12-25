// A page of Markdown (the documentation), in the app's look: headings with anchors, tables, code, links and pictures.
// What a link or a picture points to is the caller's to say (the docs know their pages and images).
import { Children, isValidElement, type ReactNode } from 'react';
import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import s from './Markdown.module.css';

/** Words of a heading, for its anchor. */
function textOf(n: ReactNode): string {
  return Children.toArray(n).map(c => typeof c === 'string' || typeof c === 'number' ? String(c)
    : isValidElement<{ children?: ReactNode }>(c) ? textOf(c.props.children) : '').join('');
}

export interface MarkdownProps {
  text: string;
  /** A heading's anchor from its words. */
  anchor: (title: string) => string;
  /** A link: what to do on a click (null: a plain link to href, opened in a new tab). */
  onLink?: (href: string) => (() => void) | null;
  /** A link's address from what the page wrote, where links are plain ones (the website). */
  href?: (href: string) => string;
  /** A picture's address from what the page wrote (undefined: not shown). */
  image?: (src: string) => string | undefined;
}

export default function MarkdownView({ text, anchor, onLink, href: address, image }: MarkdownProps) {
  const heading = (Tag: 'h2' | 'h3' | 'h4') => ({ children }: { children?: ReactNode }) => <Tag id={anchor(textOf(children))}>{children}</Tag>;
  const components: Components = {
    h1: heading('h2'), h2: heading('h2'), h3: heading('h3'), h4: heading('h4'),
    a: ({ href = '', children }) => {
      if (address) return <a href={address(href)}>{children}</a>;
      const go = onLink?.(href);
      return go ? <a href={href} onClick={e => { if (e.button === 0 && !e.ctrlKey && !e.metaKey) { e.preventDefault(); go(); } }}>{children}</a>
        : <a href={href} target="_blank" rel="noopener">{children}</a>;
    },
    img: ({ src = '', alt = '' }) => { const url = image ? image(String(src)) : String(src); return url ? <img src={url} alt={alt} loading="lazy" /> : null; },
    table: ({ children }) => <div className={s.table}><table>{children}</table></div>,
  };
  return <div className={s.root}><ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>{text}</ReactMarkdown></div>;
}
