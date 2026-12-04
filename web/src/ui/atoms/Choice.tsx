// On/off and one-of-a-few controls: Toggle (a setting), Check (an item in a list), Radio, Segmented
// (a mode or a filter), Slider, and the chip toggle.
import { Checkbox, Chip, Group, Radio as MRadio, SegmentedControl, Slider as MSlider, Switch,
  type CheckboxProps, type RadioGroupProps, type RadioProps, type SegmentedControlProps, type SliderProps } from '@mantine/core';

export function Toggle({ checked, onChange, label, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; disabled?: boolean }) {
  return <Switch checked={checked} disabled={disabled} aria-label={label} onChange={e => onChange(e.currentTarget.checked)} />;
}

export function Check({ onChange, ...p }: Omit<CheckboxProps, 'onChange'> & { onChange: (v: boolean) => void }) {
  return <Checkbox {...p} onChange={e => onChange(e.currentTarget.checked)} />;
}

export const Radio = (p: RadioProps) => <MRadio {...p} />;
export function RadioGroup({ onChange, ...p }: Omit<RadioGroupProps, 'onChange'> & { onChange: (v: string) => void }) {
  return <MRadio.Group {...p} onChange={onChange} />;
}

/** One of a few, side by side. data: [value, label] pairs, or Mantine's own items (to disable one). */
export function Segmented<T extends string>({ data, value, onChange, ...p }: Omit<SegmentedControlProps, 'data' | 'onChange' | 'value'> & {
  data: ([T, string] | { value: T; label: string; disabled?: boolean })[]; value: T; onChange: (v: T) => void }) {
  return <SegmentedControl {...p} value={value} onChange={v => onChange(v as T)}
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
