// A choice from a list, with a way out of it: every list has Custom, which says it in words of one's own instead.
import { Dropdown, type DropdownProps, TextArea, TextField } from 'comfyshelf';

export const CUSTOM = 'custom';
export interface Option { id: string; label: string; group?: string; tip?: string }

/** none: what it says with nothing chosen. text, onText: the words of Custom. lines: they take more than one line. */
export function Preset({ label, options, value, onChange, text, onText, none, placeholder, lines, size = 'xs', inside }: { label: string; options: Option[]; value: string; onChange: (v: string) => void;
  text: string; onText: (v: string) => void; none: string; placeholder?: string; lines?: boolean; size?: string; inside?: boolean /* of a panel that closes on a click outside: its list is part of it */ }) {
  const groups = [...new Set(options.map(o => o.group ?? ''))], own = value === CUSTOM, items = (g: string) => options.filter(o => (o.group ?? '') === g).map(o => ({ value: o.id, label: o.label }));
  const words = { size, value: text, onChange: onText, placeholder, 'aria-label': `${label}, in your own words` };
  return <div style={{ display: 'flex', flexDirection: 'column', gap: 6, minWidth: 0 }}>
    <Dropdown size={size} auto={none} value={value} onChange={onChange} aria-label={label} searchable={options.length > 12} comboboxProps={inside ? { withinPortal: false } : undefined}
      data={[{ value: CUSTOM, label: 'Custom' }, ...groups.flatMap((g): object[] => g ? [{ group: g, items: items(g) }] : items(g))] as DropdownProps['data']}
      renderOption={({ option }) => { const tip = options.find(o => o.id === option.value)?.tip; return tip ? <span><span style={{ display: 'block' }}>{option.label}</span><small style={{ color: 'var(--cs-muted)' }}>{tip}</small></span> : <span>{option.label}</span>; }} />
    {own && (lines ? <TextArea {...words} minRows={2} maxRows={8} /> : <TextField {...words} />)}
  </div>;
}
