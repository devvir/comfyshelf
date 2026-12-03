// The entries of the filter lists (sidebar and the "All values" window): prompts, prompt categories and chips.
import { useRef, useState } from 'react';
import { Autocomplete, Tooltip } from '@mantine/core';
import type { FacetItem, PromptItem } from '../../api/types';
import { num } from '../../lib/format';
import { useUi } from '../../store/ui';
import { session } from '../../store/session';
import { showMenu } from '../../components/ContextMenu';
import { usePref } from '../../api/queries';
import { toastError } from '../../components/notify';
import { catOpen, saveAlias, saveCategory } from '../names/aliases';
import { useAliasOptions } from '../names/useAliasOptions';
import { AliasText } from '../../components/AliasText';
import { pick, setSel, undoDoubleClick } from './selection';
import s from './FilterItems.module.css';

const useOn = (k: string, v: string | number) => useUi(u => (u.f[k] || []).includes(String(v)));

export function Chip({ k, o }: { k: string; o: FacetItem }) {
  const on = useOn(k, o.value);
  return <div className={s.chip} data-on={on || undefined} role="button" tabIndex={0} data-v={String(o.value)}
    onClick={e => pick(e, k, String(o.value))}
    onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(e, k, String(o.value)); } }}>
    {o.label || num(o.value)}<small>{o.count}</small>
  </div>;
}

/** The inline alias editor that replaces an entry's name. */
function AliasEdit({ o, done }: { o: PromptItem; done: () => void }) {
  const [v, setV] = useState(o.alias || '');
  const options = useAliasOptions();
  const finished = useRef(false);
  const finish = async (keep: boolean) => {
    if (finished.current) return; finished.current = true;
    done();
    const alias = v.trim();
    if (!keep || alias === (o.alias || '')) return;
    try { if (o.category) await saveCategory(o.alias!, alias); else await saveAlias(o.hashes || [], alias, [o.value]); } catch (e) { toastError(e); }
  };
  return <Autocomplete size="xs" autoFocus value={v} onChange={setV} data={options} limit={30} aria-label="Prompt alias" classNames={{ input: s.aliasInput }}
    placeholder={o.category ? 'category' : (o.members || 1) > 1 ? 'alias for these prompts' : 'alias for #' + (o.hashes?.[0] || '').slice(0, 8)}
    onClick={e => e.stopPropagation()} onDoubleClick={e => e.stopPropagation()}
    onKeyDown={e => { e.stopPropagation(); if (e.key === 'Enter') finish(true); if (e.key === 'Escape') finish(false); }}
    onBlur={() => finish(true)} />;
}

function promptMenu(o: PromptItem, rename: () => void, x: number, y: number) {
  showMenu(x, y, [{ h: o.category ? `Category “${o.alias}”` : o.alias ? `Prompt group “${o.alias}”` : `Prompt #${o.label}` },
    { label: 'New task from its newest image...', run: () => session().set({ gen: { prompt: o.value } }) },
    { label: o.alias ? 'Rename...' : 'Name...', run: rename },
    { label: 'Show only this', run: () => setSel('prompt', [o.value]) }]);
}

/** A prompt (or alias group) entry. main: a category's own name, shown as "(main)". */
export function PromptEntry({ o, wide, label, main }: { o: PromptItem; wide?: boolean; label?: string; main?: boolean }) {
  const on = useOn('prompt', o.value);
  const [editing, setEditing] = useState(false);
  const name = editing ? <AliasEdit o={o} done={() => setEditing(false)} />
    : o.exact ? <><span className={s.lbl}><AliasText alias={o.alias} /></span> <span className="hash">#{o.label}</span><span className={s.tag} data-exact>exact</span></>
    : main ? <span className={`${s.lbl} muted`}>(main)</span>
    : o.alias ? <span className={s.lbl}>{label ?? o.label}</span>
    : <><span className={`${s.lbl} hash`}>#{o.label}</span><span className={s.tag}>unnamed</span></>;
  return (
    <div className={s.prompt} data-on={on || undefined} data-unnamed={!o.alias || undefined} role="button" tabIndex={0} data-v={o.value}
      title={`${o.text || ''}${o.negative ? '\nNegative: ' + o.negative : ''}\n\nDouble-click or F2: name it`}
      onClick={e => { if (!editing) pick(e, 'prompt', o.value); }}
      onDoubleClick={() => { undoDoubleClick(); setEditing(true); }}
      onKeyDown={e => {
        if (editing) return;
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(e, 'prompt', o.value); }
        if (e.key === 'F2') setEditing(true);
      }}
      onContextMenu={e => { e.preventDefault(); promptMenu(o, () => setEditing(true), e.clientX, e.clientY); }}>
      {name} {!editing && <small className="muted">{o.count}{(o.members || 1) > 1 ? ` · ${o.members} prompts` : ''}</small>}
      {!main && <div className={s.text}>{o.text}</div>}
      {wide && o.negative && <div className={s.neg}>− {o.negative}{(o.members || 1) > 1 ? ` (and ${o.members! - 1} more)` : ''}</div>}
    </div>
  );
}

/** A category: picking it filters by all its names and opens it; its arrow only opens or closes it (several
 * stay open). Open, its names show below it (up to the setting, then "Show all"). */
export function CategoryEntry({ o, wide, searching }: { o: PromptItem; wide?: boolean; searching?: boolean }) {
  const on = useOn('prompt', o.value);
  const open = useUi(u => u.openCats.includes(o.alias!)) || !!searching;
  const part = useUi(u => !(u.f.prompt || []).includes(o.value) && (o.children || []).some(ch => (u.f.prompt || []).includes(ch.value)));
  const limit = usePref<number>('category_names') ?? 10;
  const [all, setAll] = useState(false);
  const [editing, setEditing] = useState(false);
  const kids = all ? o.children || [] : (o.children || []).slice(0, limit);
  return (
    <>
      <div className={`${s.prompt} ${s.cat}`} data-on={on || undefined} data-part={part || undefined} role="button" tabIndex={0} data-v={o.value}
        title={`All of “${o.label}”\n\nDouble-click or F2: rename the category`}
        onClick={e => { if (!editing) pick(e, 'prompt', o.value); }}
        onDoubleClick={() => { undoDoubleClick(); setEditing(true); }}
        onKeyDown={e => {
          if (editing) return;
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(e, 'prompt', o.value); }
          if (e.key === 'F2') setEditing(true);
        }}
        onContextMenu={e => { e.preventDefault(); promptMenu(o, () => setEditing(true), e.clientX, e.clientY); }}>
        <Tooltip label={`${open ? 'Hide' : 'Show'} its names`}>
          <button className={s.arrow} aria-expanded={open} aria-label={`${open ? 'Hide' : 'Show'} the names in ${o.label}`}
            onClick={e => { e.stopPropagation(); catOpen.toggle(o.alias!); }}>{open ? '▾' : '▸'}</button>
        </Tooltip>
        {editing ? <AliasEdit o={o} done={() => setEditing(false)} /> : <>
          <span className={s.lbl}>{o.label}</span> <span className={s.tag}>{o.children?.length} names</span> <small className="muted">{o.count}</small></>}
      </div>
      {open && <div className={s.children}>
        {kids.map(ch => <PromptEntry key={ch.value} o={ch} wide={wide} main={ch.alias === o.alias} label={ch.alias!.slice(o.alias!.length + 1)} />)}
        {kids.length < (o.children?.length || 0) && <button className={s.showAll} onClick={() => setAll(true)}>Show all {o.children!.length}</button>}
      </div>}
    </>
  );
}

export function FilterEntry({ k, o, wide, searching }: { k: string; o: FacetItem | PromptItem; wide?: boolean; searching?: boolean }) {
  if (k !== 'prompt') return <Chip k={k} o={o as FacetItem} />;
  const p = o as PromptItem;
  return p.category ? <CategoryEntry o={p} wide={wide} searching={searching} /> : <PromptEntry o={p} wide={wide} />;
}
