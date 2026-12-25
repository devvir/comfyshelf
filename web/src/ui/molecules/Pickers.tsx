// Picking from ComfyUI's lists and the app's own choices: ComfySelect (a model, sampler, scheduler or LoRA),
// LoraList (LoRAs with a strength each), SeedsPicker,
// ScopePicker (which images), StarRating, and OrderedPicker (up to N fields, in order).
import { MODEL_FILE } from '../../lib/format';
import { useRef, useState } from 'react';
import { Group, Popover, Stack, Text, UnstyledButton } from '@mantine/core';
import { Button, Dropdown, GhostButton, Icon, IconButton, NumberField, Radio, RadioGroup, TextField, Tip, type DropdownProps } from '../atoms';
import s from './Pickers.module.css';

/** One of ComfyUI's files or names, searchable; auto: the "each image's own" entry. fullNames: files with their extension. */
export function ComfySelect({ fullNames, ...p }: DropdownProps & { fullNames?: boolean }) {
  // a value the list no longer has (a file since removed) is shown like the others, without its extension
  const flat = (items: readonly any[]): string[] => items.flatMap(o => typeof o === 'string' ? [o] : 'group' in o ? flat(o.items) : [o.value]);
  const data = typeof p.value === 'string' && p.value && !flat(p.data as any[]).includes(p.value) ? [p.value, ...(p.data as any[])] : p.data;
  return <Dropdown searchable nothingFoundMessage="No match" maxDropdownHeight={420} {...p} data={fullNames ? data as DropdownProps['data'] : plainNames(data as DropdownProps['data'])} />;
}

const EXT = MODEL_FILE;
/** File names shown without their extension (the value keeps it: it is the file). Two files that differ only by
 * their extension keep theirs, and two of one name in different folders say their folder, so they can be told apart. */
export function plainNames(data: DropdownProps['data']): DropdownProps['data'] {
  const names: string[] = [];
  const walk = (items: readonly any[], f: (value: string, label: string | undefined) => unknown): any[] => items.map(o =>
    typeof o === 'string' ? f(o, undefined) : 'group' in o ? { ...o, items: walk(o.items, f) } : { ...o, ...(f(o.value, o.label) as object) });
  walk(data as any[], v => { names.push(v.replace(EXT, '')); return {}; });
  const twice = new Set(names.filter((n, i) => names.indexOf(n) !== i));
  const shown = (value: string, label: string | undefined) => { const plain = value.replace(EXT, ''); return label !== undefined && label !== value ? label : twice.has(plain) ? value : plain; };
  const uses = new Map<string, Set<string>>();
  walk(data as any[], (v, l) => { const t = shown(v, l); uses.set(t, (uses.get(t) ?? new Set()).add(v)); return {}; });
  const folder = (v: string) => v.replace(/\\/g, '/').split('/').slice(0, -1).join('/') || 'no folder';
  return walk(data as any[], (value, label) => {
    const t = shown(value, label);
    return { value, label: uses.get(t)!.size > 1 && MODEL_FILE.test(value) ? `${t} (${folder(value)})` : t };
  });
}

/** A strength being typed: what is typed shows as typed ("-", "0.", nothing yet), and the list hears of it only
 * once it is a number; left unfinished, the field goes back to the strength it had. */
function Strength({ value, label, disabled, onChange, onCommit }: { value: number | ''; label: string; disabled?: boolean; onChange: (v: number) => void; onCommit: () => void }) {
  const [typed, setTyped] = useState<string | number | null>(null);
  return <NumberField kind="strength" w={84} value={typed ?? value} disabled={disabled} aria-label={label}
    onChange={x => { setTyped(x); if (typeof x === 'number' && !Number.isNaN(x)) onChange(x); }}
    onCommit={() => { setTyped(null); onCommit(); }} />;
}

export interface LoraValue { name: string; strength: number; clip?: number | null; needed?: boolean }
export interface LoraQuick { label: string; name: string | null; strength: number }
/** LoRAs, each with a strength: picked, changed and removed in place. onChange: as you edit; onCommit: when
 * done (picked, removed, left the strength). clip: a second strength, for the text encoder (a LoRA whose clip is
 * null changes the model only: its field stays empty). quick: LoRAs added at a click (one without a file is not
 * downloaded yet). needed: the workflow is built on it, so it is locked until its lock is opened. */
export function LoraList({ value, names, onChange, onCommit, disabled, clip, quick = [] }: {
  value: LoraValue[]; names: string[]; onChange: (v: LoraValue[]) => void; onCommit: (v: LoraValue[]) => void; disabled?: boolean;
  clip?: boolean; quick?: LoraQuick[] }) {
  const edit = (i: number, l: Partial<LoraValue>) => value.map((x, j) => j === i ? { ...x, ...l } : x);
  const fresh = (name: string, strength = 1): LoraValue => clip ? { name, strength, clip: 1 } : { name, strength };
  const base = (n: string) => n.replace(/\\/g, '/').split('/').pop()!.toLowerCase();
  const offer = quick.filter(q => !q.name || !value.some(v => base(v.name) === base(q.name!)));
  return <Stack gap={6}>
    {clip && value.length > 0 && <Group gap={6} wrap="nowrap" className={s.loraHead}>
      <Text size="xs" c="dimmed" style={{ flex: 1 }}>LoRA</Text><Text size="xs" c="dimmed" w={84}>Model</Text><Text size="xs" c="dimmed" w={84}>CLIP</Text><span className={s.loraGap} />
    </Group>}
    {value.map((l, i) => <Group key={i} gap={6} wrap="nowrap">
      <ComfySelect style={{ flex: 1 }} value={l.name || null} placeholder="LoRA" data={l.name && !names.includes(l.name) ? [l.name, ...names] : names} disabled={disabled || l.needed} aria-label="LoRA"
        onChange={x => onCommit(edit(i, { name: x }))} />
      <Strength value={l.strength} disabled={disabled} label={clip ? 'Model strength' : 'Strength'}
        onChange={x => onChange(edit(i, { strength: x }))} onCommit={() => onCommit(value)} />
      {clip && <Strength value={l.clip ?? ''} disabled={disabled || l.clip == null} label="CLIP strength"
        onChange={x => onChange(edit(i, { clip: x }))} onCommit={() => onCommit(value)} />}
      {l.needed ? <IconButton icon="lock" iconSize={16} label="Unlock" tip="Needed by this workflow. Click to unlock" disabled={disabled} onClick={() => onChange(edit(i, { needed: false }))} />
        : <IconButton icon="close" iconSize={16} label="Remove" tip={false} disabled={disabled} onClick={() => onCommit(value.filter((_, j) => j !== i))} />}
    </Group>)}
    <Group gap="sm">
      <GhostButton leftSection={<Icon name="plus" size={14} />} disabled={disabled}
        onClick={() => onChange([...value, fresh('')])}>Add LoRA</GhostButton>
      {offer.map(q => <GhostButton key={q.label} leftSection={<Icon name="plus" size={14} />} disabled={disabled || !q.name} title={q.name ? undefined : 'Not downloaded'}
        onClick={() => onCommit([...value, fresh(q.name!, q.strength)])}>{q.label}</GhostButton>)}
    </Group>
  </Stack>;
}

export type Seeds = { mode: 'same' | 'random' | 'list'; count: number; spec: string };
/** This same seed (when there is one: `same` names it), N random ones, or a range. onPick: you chose (the window stops choosing for you).
 * note: a line under the choices (what happens to seeds already made). */
export function SeedsPicker({ value, onChange, onPick, same, each, note = 'Finished images are skipped' }: { value: Seeds; onChange: (v: Seeds) => void;
  onPick?: () => void; same: string; each?: boolean; note?: string }) {
  // each change is made over the last one told, not over the value of the last render: a field taken (focused) picks
  // its choice and what is typed follows at once, before the window has drawn the choice (a count typed was lost, or
  // the choice undone)
  const last = useRef(value);
  last.current = value;
  const put = (change: Partial<Seeds>) => { last.current = { ...last.current, ...change }; onChange(last.current); };
  // only a change of choice is told, so it never undoes what is typed meanwhile
  const to = (mode: Seeds['mode']) => { onPick?.(); if (mode !== last.current.mode) put({ mode }); };
  return <RadioGroup className={s.seeds} value={value.mode} aria-label="Seeds" onChange={v => to(v as Seeds['mode'])}>
    <Stack gap={8}>
      {same && <Radio value="same" label={same} />}
      <Group gap={8}><Radio value="random" aria-label="Random seeds" />
        <NumberField kind="count" w={110} value={value.count} aria-label="How many random seeds" onFocus={() => to('random')} onChange={v => put({ count: Number(v) || 1 })} />
        <Text size="sm">random seeds{each ? ' each' : ''}</Text></Group>
      <Group gap={8}><Radio value="list" aria-label="Seed range" />
        <TextField w={110} placeholder="1-100, 250" value={value.spec} aria-label="Seeds to use" onFocus={() => to('list')} onChange={v => put({ spec: v })} />
        <Text size="sm">range{each ? ', each' : ''}</Text></Group>
      {note && <Text size="xs" c="dimmed">{note}</Text>}
    </Stack>
  </RadioGroup>;
}

/** Which files a window acts on: [value, label] options; shown only with a choice to make. */
export function ScopePicker<T extends string>({ value, onChange, options }: { value: T; onChange: (v: T) => void; options: [T, string, number][] }) {
  if (options.length < 2) return null;
  return <RadioGroup value={value} onChange={v => onChange(v as T)} label="Apply to" labelProps={{ c: 'dimmed', fw: 400, fz: 13 }}>
    <Group gap="md" mt={4}>{options.map(([v, label]) => <Radio key={v} value={v} label={label} />)}</Group>
  </RadioGroup>;
}

/** Stars: click one to give that many, the same again to take them off; predicted ones outlined until you give yours. */
/** onRate left out: the stars are shown, not given (a space where nothing may be changed). */
export function StarRating({ value, predicted, onRate }: { value: number; predicted: number; onRate?: (k: number) => void }) {
  if (!onRate) return <Group gap={2} className={s.rate} role="img" aria-label={value ? `${value} of 5 stars` : 'No stars'}>
    {[1, 2, 3, 4, 5].map(k => <span key={k} className={s.star} data-on={k <= value || undefined} data-auto={(!value && k <= predicted) || undefined}>★</span>)}
  </Group>;
  return <Group gap={2} className={s.rate} role="group" aria-label="Stars">
    {[1, 2, 3, 4, 5].map(k => <UnstyledButton key={k} className={s.star} data-on={k <= value || undefined} data-auto={(!value && k <= predicted) || undefined}
      title={`${k === value ? 'Remove stars' : k === predicted && !value ? 'Confirm' : '★'.repeat(k)} (${k})`} onClick={() => onRate(k)}>★</UnstyledButton>)}
    {!value && predicted > 0 && <Text size="xs" c="dimmed" ml={6}>predicted</Text>}
  </Group>;
}

/** Several of the options, in the order picked (the first counts first); stays open while picking. label: the
 * button's text; note: a line under the options (the limit). */
export function OrderedPicker({ options, value, onToggle, label, tip, note }: {
  options: [string, string][]; value: string[]; onToggle: (v: string) => void; label: string; tip: string; note: string }) {
  return <Popover position="bottom-start" shadow="xl">
    {/* the tooltip outside the target: inside, it would keep the button's click from the popover */}
    <Tip label={tip}><Popover.Target>
      <Button size="compact-sm" className={s.axis} rightSection="▾">{label}</Button>
    </Popover.Target></Tip>
    <Popover.Dropdown p={4}>
      {options.map(([v, name]) => {
        const k = value.indexOf(v);
        return <UnstyledButton key={v} className={s.pick} data-on={k >= 0 || undefined} role="menuitemcheckbox" aria-checked={k >= 0} onClick={() => onToggle(v)}>
          {k >= 0 ? `${k + 1} · ` : ''}{name}</UnstyledButton>;
      })}
      <Text size="xs" c="dimmed" px={8} py={4}>{note}</Text>
    </Popover.Dropdown>
  </Popover>;
}

/** Several of a few options, or none of them said (auto: what the app tells, shown as such). The button says what is
 * picked; the list stays open while picking. onChange(null): back to auto. */
/** auto: what Auto picks, short, on the button; why: how Auto came to it, in its list only (a phone has no room). */
export function MultiPicker({ options, value, auto, why, onChange, label }: {
  options: [string, string][]; value: string[] | null; auto: string; why?: string; onChange: (v: string[] | null) => void; label: string }) {
  const names = Object.fromEntries(options), shown = value === null ? `auto: ${auto}` : value.map(v => names[v] ?? v).join(', ') || 'None';
  return <Popover position="bottom-start" shadow="xl">
    <Popover.Target>
      <Button size="compact-sm" className={`${s.axis} ${s.fit}`} classNames={{ label: s.cut }} rightSection="▾" aria-label={`${label}: ${shown}`}
        title={shown}>{shown}</Button>
    </Popover.Target>
    <Popover.Dropdown p={4}>
      <UnstyledButton className={s.pick} data-on={value === null || undefined} role="menuitemcheckbox" aria-checked={value === null}
        onClick={() => onChange(null)}>{`Auto: ${auto}${why ? `, ${why}` : ''}`}</UnstyledButton>
      {options.map(([v, name]) => {
        const on = value !== null && value.includes(v);
        return <UnstyledButton key={v} className={s.pick} data-on={on || undefined} role="menuitemcheckbox" aria-checked={on}
          onClick={() => { const now = value ?? []; const next = on ? now.filter(x => x !== v) : [...now, v]; onChange(next.length ? options.map(o => o[0]).filter(o => next.includes(o)) : null); }}>
          {name}</UnstyledButton>;
      })}
    </Popover.Dropdown>
  </Popover>;
}
