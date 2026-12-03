// The settings (gear, top right), as the server keeps them: P.key is the value in use.
import { api } from './util.js';

export const P = {};
export let PREFS = [];  // each setting: key, group, label, kind, default, hint, min, max, options, value

export async function loadPrefs() {
  PREFS = await api('/api/prefs');
  for (const p of PREFS) P[p.key] = p.value;
}
