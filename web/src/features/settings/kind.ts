// What a kind of setting is made of (kinds/<name>.tsx), and what several kinds share.
import type { ReactNode } from 'react';
import type { Pref } from '../../api/types';

/** What a setting's field gets: the setting, the value being edited, and saving it. */
export interface FieldProps { p: Pref; v: any; setV: (v: any) => void; save: (v: unknown) => void; off: boolean; listed: string[]; error: boolean }

export interface KindDef {
  /** The kind, or the kinds, this is the field of. */
  id: string | string[];
  Field: (f: FieldProps) => ReactNode;
  /** A value as words (what "Back to ..." names). Default: the value itself. */
  shown?: (p: Pref, v: any) => string;
  /** What the field edits, from the stored value. Default: the value as words. */
  local?: (p: Pref, v: any) => any;
  /** May be left empty when its default is none: each image's own then. */
  own?: boolean;
  /** Which of ComfyUI's lists the field offers (its `listed`). */
  lists?: (p: Pref) => 'checkpoints' | 'samplers' | 'schedulers' | 'loras' | 'upscalers';
  /** The button that puts the default back: false for none; else when it is lit and what it says. */
  auto?: false | { active: (p: Pref) => boolean; title: string };
}

export const OWN = "Each image's own";
/** A choice's or preset's (value, label). */
export const pairs = (p: Pref) => p.options as [string, string][];
export const labelOf = (p: Pref, v: string) => pairs(p).find(o => o[0] === v)?.[1] ?? v;
