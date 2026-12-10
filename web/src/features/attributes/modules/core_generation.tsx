// LoRA strength in the sidebar: a value or a range ("0.2", "0-0.3"), typed. Its values are not listed: any number is one.
import { Ranges } from '../types/text';
import s from '../../gallery/Sidebar.module.css';
import type { FilterProps, ModuleUI } from '../ui';

function Strength({ a }: FilterProps) {
  const name = a.params.find(p => p.narrows)?.name;
  return name ? <><h3 className={s.h}>{a.label}</h3><Ranges name={name} decimal label={a.label} /></> : null;
}

export const ui: ModuleUI = { module: 'core_generation', filters: { lora_strength: Strength } };
