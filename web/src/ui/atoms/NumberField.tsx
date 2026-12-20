// A number. kind sets its range and step once for the whole app (denoise, CFG, steps, seed, size...);
// onCommit: called with the value when you leave the field or press Enter (fields saved as you go).
// Entering it (Tab or click) selects the number, so typing replaces it.
// While you type, the field shows what you typed: emptied (cut, deleted) it stays empty, and onChange hears only
// numbers. What is not a number reaches onChange when you leave the field, where the view decides what it means.
import { useState } from 'react';
import { NumberInput, type NumberInputProps } from '@mantine/core';

export type NumberKind = 'int' | 'float' | 'denoise' | 'cfg' | 'steps' | 'seed' | 'size' | 'count' | 'strength';
const KINDS: Record<NumberKind, Partial<NumberInputProps>> = {
  int: { step: 1, decimalScale: 0 },
  float: { step: 0.05, decimalScale: 3 },
  denoise: { step: 0.05, min: 0.05, max: 1, decimalScale: 2 },
  cfg: { step: 0.5, min: 0, max: 30, decimalScale: 2 },
  steps: { step: 1, min: 1, max: 150, decimalScale: 0 },
  seed: { step: 1, min: 0, decimalScale: 0 },
  size: { step: 16, min: 64, decimalScale: 0 },
  count: { step: 1, min: 1, max: 1000, decimalScale: 0 },
  strength: { step: 0.05, min: -5, max: 5, decimalScale: 2 },
};

export interface NumberFieldProps extends Omit<NumberInputProps, 'onChange'> {
  kind?: NumberKind;
  onChange?: (v: number | string) => void;
  onCommit?: (v: number | string) => void;
}

export function NumberField({ kind = 'float', onCommit, onChange, value, ...p }: NumberFieldProps) {
  const [typed, setTyped] = useState<number | string | null>(null);  // while focused: what is in the field
  const now = typed ?? value ?? '';
  return <NumberInput {...KINDS[kind]} {...p} value={now}
    onChange={v => { setTyped(v); if (typeof v === 'number') onChange?.(v); }}
    onFocus={e => { e.currentTarget.select(); p.onFocus?.(e); }}
    onBlur={e => {
      // what is in the field is what counts: a change the field missed (a value typed over a selection) is taken too
      const shown = e.currentTarget.value.replace(/[^\d.eE+-]/g, '');
      if (typed !== null && typeof typed !== 'number') onChange?.(typed);  // as typed (a seed past 2^53 stays exact)
      else if (typed === null && shown !== '' && Number.isSafeInteger(Math.trunc(Number(shown))) && Number(shown) !== Number(value)) onChange?.(Number(shown));
      setTyped(null);
      onCommit?.(now);
      p.onBlur?.(e);
    }}
    onKeyDown={e => { if (e.key === 'Enter') onCommit?.(now); p.onKeyDown?.(e); }} />;
}
