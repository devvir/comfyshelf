// A folder path: picked by searching, as text; given as one string, / between folders (types/text.tsx).
import { OneText, Searched } from './text';
import type { TypeUI } from '../ui';

export const ui: TypeUI = { type: 'path', Filter: Searched, Editor: OneText, hint: 'Use / for subfolders' };
