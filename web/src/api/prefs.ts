// A setting changed, as a layer for hopeful() (api/hopeful.ts): every view that reads the settings shows the new
// value before the server has answered.
import { over, type Layer } from './hopeful';
import { K } from './keys';
import type { Pref } from './types';

export const prefSet = (key: string, value: unknown): Layer[] =>
  [over<Pref[] | undefined>(K.prefs, ps => ps?.map(p => p.key === key ? { ...p, value } as Pref : p))];
