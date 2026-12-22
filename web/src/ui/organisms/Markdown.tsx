// A page of Markdown (MarkdownView.tsx), fetched with its renderer the first time one is shown: the renderer is
// large, and most visits never show a page.
import { lazy, Suspense } from 'react';
import type { MarkdownProps } from './MarkdownView';

export type { MarkdownProps } from './MarkdownView';
const View = lazy(() => import('./MarkdownView'));

export const Markdown = (p: MarkdownProps) => <Suspense fallback={null}><View {...p} /></Suspense>;
