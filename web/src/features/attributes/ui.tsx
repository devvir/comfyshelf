// What an attribute looks like on the page. Each type has a file in types/ (its filter in the sidebar), and a
// module may give an attribute of its own a look of its own (modules/<module>.tsx): both found by file name,
// so a type or a module is one new file here and one on the server (app/attributes).
import type { ComponentType } from 'react';
import type { Card, Facet, Facets } from '../../api/types';
import type { Attribute } from './api';

export interface FilterProps {
  a: Attribute;
  /** Its values with their counts (an attribute that lists values), and the sidebar's other numbers. */
  facet: Facet<any>;
  F: Facets;
}

export interface EditorProps {
  a: Attribute;
  value: unknown;
  onChange: (v: unknown) => void;
  /** The values it has now, for suggestions. */
  known: string[];
  size?: 'xs';
  placeholder?: string;
  className?: string;
}

export interface TypeUI {
  type: string;
  Filter?: ComponentType<FilterProps>;
  /** Giving it a value: the field in its window. */
  Editor?: ComponentType<EditorProps>;
  /** A line under the field. */
  hint?: string;
  /** A value as text (side panel). */
  text?: (v: unknown, a: Attribute) => string;
}

export interface ModuleUI {
  module: string;
  /** Filters of its own, by attribute id. */
  filters?: Record<string, ComponentType<FilterProps>>;
  /** A value as text where the image is at hand (side panel), by attribute id: what the module knows of it added. */
  texts?: Record<string, (v: unknown, a: Attribute, of: Card) => string>;
}

const types: Record<string, TypeUI> = Object.fromEntries(Object.values(import.meta.glob<{ ui: TypeUI }>('./types/*.tsx', { eager: true })).map(m => [m.ui.type, m.ui]));
const modules: Record<string, ModuleUI> = Object.fromEntries(Object.values(import.meta.glob<{ ui: ModuleUI }>('./modules/*.tsx', { eager: true })).map(m => [m.ui.module, m.ui]));

/** An extension's page code adds its types' and attributes' look (extension/run.ts); the app's own stay. */
export function register(x: TypeUI | ModuleUI) {
  if ('type' in x && x.type && !types[x.type]) types[x.type] = x;
  else if ('module' in x && x.module) modules[x.module] = { ...modules[x.module], ...x, filters: { ...modules[x.module]?.filters, ...x.filters }, texts: { ...modules[x.module]?.texts, ...x.texts } };
}

/** Whether the page has a look for a type (an extension's comes with its page code). */
export const hasLook = (type: string) => type in types;

const NONE = { items: [], total: 0 };

/** An attribute's filter in the sidebar: its module's own, else its type's (none: not shown). */
export function FilterOf({ a, F }: { a: Attribute; F: Facets }) {
  const C = modules[a.module]?.filters?.[a.id] ?? types[a.type]?.Filter;
  return C ? <C a={a} facet={F.values[a.key] ?? NONE} F={F} /> : null;
}

/** The field that gives an attribute a value (its type's). */
export function EditorOf(p: EditorProps) {
  const C = types[p.a.type]?.Editor;
  return C ? <C {...p} /> : null;
}

export const hintOf = (a: Attribute) => types[a.type]?.hint;

/** A value as text: its module's way where the image is given, else its type's, else plain (a list joined; nothing: none). */
export function textOf(a: Attribute, v: unknown, of?: Card): string {
  const m = of && modules[a.module]?.texts?.[a.id];
  if (m) return m(v, a, of);
  const t = types[a.type]?.text;
  if (t) return t(v, a);
  if (Array.isArray(v)) return v.join(', ') || 'none';
  return v == null || v === '' ? 'none' : String(v);
}
