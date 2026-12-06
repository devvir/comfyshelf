// What an attribute looks like on the page. Each type has a file in types/ (its filter in the sidebar), and a
// module may give an attribute of its own a look of its own (modules/<module>.tsx): both found by file name,
// so a type or a module is one new file here and one on the server (app/attributes).
import type { ComponentType } from 'react';
import type { Facet, Facets } from '../../api/types';
import type { Attribute } from './api';

export interface FilterProps {
  a: Attribute;
  /** Its values with their counts (an attribute that lists values), and the sidebar's other numbers. */
  facet: Facet<any>;
  F: Facets;
}

export interface TypeUI {
  type: string;
  Filter?: ComponentType<FilterProps>;
}

export interface ModuleUI {
  module: string;
  /** Filters of its own, by attribute id. */
  filters?: Record<string, ComponentType<FilterProps>>;
}

const types = Object.fromEntries(Object.values(import.meta.glob<{ ui: TypeUI }>('./types/*.tsx', { eager: true })).map(m => [m.ui.type, m.ui]));
const modules = Object.fromEntries(Object.values(import.meta.glob<{ ui: ModuleUI }>('./modules/*.tsx', { eager: true })).map(m => [m.ui.module, m.ui]));

const NONE = { items: [], total: 0 };

/** An attribute's filter in the sidebar: its module's own, else its type's (none: not shown). */
export function FilterOf({ a, F }: { a: Attribute; F: Facets }) {
  const C = modules[a.module]?.filters?.[a.id] ?? types[a.type]?.Filter;
  return C ? <C a={a} facet={F.values[a.key] ?? NONE} F={F} /> : null;
}
