// The documentation as the website shows it: ComfyShelf's pages with those of the extensions that come with it.
import { withPages } from '../src/docs';

const files = import.meta.glob<string>('../../extensions/*/docs/*.md', { query: '?raw', import: 'default', eager: true });
const images = import.meta.glob<string>('../../extensions/*/docs/images/*', { query: '?url', import: 'default', eager: true });
withPages(Object.entries(files).map(([path, text]) => ({ name: path.split('/').pop()!.replace(/\.md$/, ''), text,
  images: Object.fromEntries(Object.entries(images).filter(([i]) => i.startsWith(path.replace(/[^/]+$/, 'images/'))).map(([i, url]) => [i.split('/').pop()!, url])) })));

export * from '../src/docs';
