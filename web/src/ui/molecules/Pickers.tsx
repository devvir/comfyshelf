// Picking from ComfyUI's lists and the app's own choices: ComfySelect (a model, sampler, scheduler or LoRA),
// LoraList (LoRAs with a strength each), LoraToggles (a workflow's LoRAs on or off), SeedsPicker,
// ScopePicker (which images), StarRating, and OrderedPicker (up to N fields, in order).
import { Group, Popover, Stack, Text, UnstyledButton } from '@mantine/core';
import { Button, Check, Dropdown, GhostButton, Icon, IconButton, NumberField, Radio, RadioGroup, Segmented, TextField, Tip, type DropdownProps } from '../atoms';
import s from './Pickers.module.css';

/** One of ComfyUI's files or names, searchable; auto: the "each image's own" entry. */
export function ComfySelect(p: DropdownProps) {
  return <Dropdown searchable nothingFoundMessage="Not in ComfyUI" maxDropdownHeight={420} {...p} />;
}

export interface LoraValue { name: string; strength: number }
/** LoRAs, each with a strength: picked, changed and removed in place. onChange: as you edit; onCommit: when
 * done (picked, removed, left the strength). */
export function LoraList({ value, names, onChange, onCommit, disabled }: {
  value: LoraValue[]; names: string[]; onChange: (v: LoraValue[]) => void; onCommit: (v: LoraValue[]) => void; disabled?: boolean }) {
  const edit = (i: number, l: Partial<LoraValue>) => value.map((x, j) => j === i ? { ...x, ...l } : x);
  return <Stack gap={6}>
    {value.map((l, i) => <Group key={i} gap={6} wrap="nowrap">
      <ComfySelect style={{ flex: 1 }} value={l.name || null} placeholder="LoRA" data={names} disabled={disabled} aria-label="LoRA"
        onChange={x => onCommit(edit(i, { name: x }))} />
      <NumberField kind="strength" w={84} value={l.strength} disabled={disabled} aria-label="Strength"
        onChange={x => onChange(edit(i, { strength: Number(x) }))} onCommit={() => onCommit(value)} />
      <IconButton icon="close" iconSize={16} label="Remove" tip={false} disabled={disabled} onClick={() => onCommit(value.filter((_, j) => j !== i))} />
    </Group>)}
    <GhostButton leftSection={<Icon name="plus" size={14} />} disabled={disabled} style={{ alignSelf: 'flex-start' }}
      onClick={() => onChange([...value, { name: '', strength: 1 }])}>Add LoRA</GhostButton>
  </Stack>;
}

export interface LoraSwitch { key: string; label: string; file: boolean }
/** A workflow's LoRAs: on or off; in a batch also "own" (each image keeps its own: null). */
export function LoraToggles({ loras, value, batch, onSet }: {
  loras: LoraSwitch[]; value: (key: string) => boolean | null; batch: boolean; onSet: (key: string, on: boolean | null) => void }) {
  const name = (l: LoraSwitch) => <>{l.label} {!l.file && <Text span size="xs" c="dimmed">not downloaded</Text>}</>;
  return <Stack gap={6}>{loras.map(l => {
    const v = value(l.key);
    return batch
      ? <Group key={l.key} gap="sm"><Segmented size="xs" value={v == null ? 'own' : v ? 'on' : 'off'}
          data={[{ value: 'own', label: 'own' }, { value: 'on', label: 'on', disabled: !l.file }, { value: 'off', label: 'off' }]}
          onChange={x => onSet(l.key, x === 'own' ? null : x === 'on')} /><Text size="sm" className="mono">{name(l)}</Text></Group>
      : <Check key={l.key} label={<span className="mono">{name(l)}</span>} checked={!!v} disabled={!l.file && !v} onChange={x => onSet(l.key, x)} />;
  })}</Stack>;
}

export type Seeds = { mode: 'same' | 'random' | 'list'; count: number; spec: string };
/** This same seed (when there is one: `same` names it), N random ones, or a range. onPick: you chose (the window stops choosing for you). */
export function SeedsPicker({ value, onChange, onPick, same, each }: { value: Seeds; onChange: (v: Seeds) => void; onPick: () => void; same: string; each?: boolean }) {
  const to = (mode: Seeds['mode']) => { onPick(); onChange({ ...value, mode }); };
  return <RadioGroup className={s.seeds} value={value.mode} aria-label="Seeds" onChange={v => to(v as Seeds['mode'])}>
    <Stack gap={8}>
      {same && <Radio value="same" label={same} />}
      <Group gap={8}><Radio value="random" aria-label="Random seeds" />
        <NumberField kind="count" w={110} value={value.count} onFocus={() => to('random')} onChange={v => onChange({ ...value, count: Number(v) || 1 })} />
        <Text size="sm">random seeds{each ? ' each' : ''}</Text></Group>
      <Group gap={8}><Radio value="list" aria-label="Seed range" />
        <TextField w={110} placeholder="1-100, 250" value={value.spec} onFocus={() => to('list')} onChange={v => onChange({ ...value, spec: v })} />
        <Text size="sm">range{each ? ', each' : ''}</Text></Group>
      <Text size="xs" c="dimmed">Done tasks are skipped</Text>
    </Stack>
  </RadioGroup>;
}

/** Which images a window acts on: [value, label] options; shown only with a choice to make. */
export function ScopePicker<T extends string>({ value, onChange, options }: { value: T; onChange: (v: T) => void; options: [T, string, number][] }) {
  if (options.length < 2) return null;
  return <RadioGroup value={value} onChange={v => onChange(v as T)} label="Images" labelProps={{ c: 'dimmed', fw: 400, fz: 13 }}>
    <Group gap="md" mt={4}>{options.map(([v, label]) => <Radio key={v} value={v} label={label} />)}</Group>
  </RadioGroup>;
}

/** Stars: click one to give that many, the same again to take them off; predicted ones outlined until you give yours. */
export function StarRating({ value, predicted, onRate }: { value: number; predicted: number; onRate: (k: number) => void }) {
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
