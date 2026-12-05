// The gallery's collection and tags filters (f.coll, f.tag; tagmode: all or any): picking and dropping them.
import { ui } from '../../store/ui';

const list = (k: 'tag' | 'coll') => ui().f[k] ?? [];
const put = (k: 'tag' | 'coll', v: string[]) => { const f = { ...ui().f }; if (v.length) f[k] = v; else delete f[k]; ui().set({ f }); };

export const hasTag = (t: string) => list('tag').some(x => x.toLowerCase() === t.toLowerCase());
export const addTag = (t: string) => { if (t.trim() && !hasTag(t)) put('tag', [...list('tag'), t.trim()]); };
export const dropTag = (t: string) => put('tag', list('tag').filter(x => x.toLowerCase() !== t.toLowerCase()));
export const toggleTag = (t: string) => hasTag(t) ? dropTag(t) : addTag(t);
/** One collection at a time (with what's below it); the same again: none. */
export const pickCollection = (c: string) => put('coll', list('coll')[0] === c ? [] : [c]);
export const dropCollection = () => put('coll', []);
