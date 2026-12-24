// On/off and one-of-a-few controls: Toggle (a setting), Check (an item in a list), Radio, Segmented
// (a mode or a filter), Slider, and the chip toggle.
import { Checkbox, Chip, Group, Loader, Radio as MRadio, SegmentedControl, Slider as MSlider, Switch,
  type CheckboxProps, type RadioGroupProps, type RadioProps, type SegmentedControlProps, type SliderProps } from '@mantine/core';
import { usePending } from './pending';

/** A setting on or off. onChange may return a promise: it flips at once, a spinner in its knob until done. */
export function Toggle({ checked: given, onChange, label, disabled, busy: applying }: {
  checked: boolean; onChange: (v: boolean) => unknown; label: string; disabled?: boolean; busy?: boolean }) {
  const { shown, busy, change } = usePending(given, onChange, applying);
  return <Switch checked={shown} disabled={disabled || busy} aria-label={label} aria-busy={busy || undefined}
    thumbIcon={busy ? <Loader size={10} color="dark" /> : undefined} onChange={e => change(e.currentTarget.checked)} />;
}

/** An item in a list. range: Shift was held (useChecks: everything from the last one clicked to this one). */
export function Check({ onChange, ...p }: Omit<CheckboxProps, 'onChange'> & { onChange: (v: boolean, range: boolean) => void }) {
  return <Checkbox {...p} onChange={e => onChange(e.currentTarget.checked, (e.nativeEvent as MouseEvent).shiftKey === true)} />;
}

export const Radio = (p: RadioProps) => <MRadio {...p} />;
/** Hidden from sight, read by a screen reader. */
const UNSEEN: React.CSSProperties = { position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap' };

/** One of a few, as radio buttons. An aria-label with no label names the group (Mantine puts the aria-label on the
 *  group's wrapper, not on the radiogroup itself): it is the label, out of sight. */
export function RadioGroup({ onChange, ...p }: Omit<RadioGroupProps, 'onChange'> & { onChange: (v: string) => void }) {
  const named = !p.label && p['aria-label'] ? { label: p['aria-label'], labelProps: { ...p.labelProps, style: UNSEEN } } : {};
  return <MRadio.Group {...p} {...named} onChange={onChange} />;
}

/** One of a few, side by side. data: [value, label] pairs, or Mantine's own items (to disable one). onChange may
 *  return a promise: the new one is chosen at once, the others unavailable until it is done. */
export function Segmented<T extends string>({ data, value: given, onChange, ...p }: Omit<SegmentedControlProps, 'data' | 'onChange' | 'value'> & {
  data: ([T, string] | { value: T; label: string; disabled?: boolean })[]; value: T; onChange: (v: T) => unknown }) {
  const { shown: value, busy, change } = usePending(given, onChange);
  return <SegmentedControl {...p} value={value} onChange={v => change(v as T)} disabled={p.disabled || busy} aria-busy={busy || undefined}
    data={data.map(d => Array.isArray(d) ? { value: d[0], label: d[1] } : d)} />;
}

export const Slider = (p: SliderProps) => <MSlider label={null} size="sm" {...p} />;

export function ChipToggle({ checked, onChange, children }: { checked: boolean; onChange: (v: boolean) => void; children: React.ReactNode }) {
  return <Chip checked={checked} onChange={onChange}>{children}</Chip>;
}

/** Several on/off options at once (value: the ids on), in the options' order. */
export function ChipGroup({ options, value, onChange, disabled, label }: {
  options: [string, string][]; value: string[]; onChange: (v: string[]) => void; disabled?: boolean; label?: string }) {
  return <Group gap={6} role="group" aria-label={label}>{options.map(([id, l]) =>
    <Chip key={id} size="sm" disabled={disabled} checked={value.includes(id)}
      onChange={on => onChange(options.map(o => o[0]).filter(x => x === id ? on : value.includes(x)))}>{l}</Chip>)}</Group>;
}
