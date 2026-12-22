// A form as rows: a label, its control, and under it a hint (or Saved, or what's wrong). FormGrid lines the
// rows up (labels in one column); FormRow full spans both (a notice, a picker). On a phone, labels go above.
// A row's tip says what it does: on hovering, focusing or tapping its label, which is underlined with dots.
import { Tooltip } from '@mantine/core';
import { Hint } from '../atoms';
import s from './Form.module.css';

export function FormGrid({ labelWidth = 'auto', children }: { labelWidth?: number | 'auto'; children: React.ReactNode }) {
  return <div className={s.grid} style={{ '--label-w': labelWidth === 'auto' ? 'auto' : labelWidth + 'px' } as React.CSSProperties}>{children}</div>;
}

export interface FormRowProps {
  label?: React.ReactNode;
  tip?: string;                                       // what it does, in a sentence or two: on its label
  children: React.ReactNode;
  hint?: React.ReactNode;                             // given (even ''), the row keeps a line for it, so Saved moves nothing
  status?: { ok?: boolean; error?: string | null };   // replaces the hint for a moment
  action?: React.ReactNode;                           // beside the control (Auto)
  disabled?: boolean;                                 // greys the label too
  full?: boolean;                                     // across both columns, no label
}

export function FormRow({ label, tip, children, hint, status, action, disabled, full }: FormRowProps) {
  if (full) return <div className={s.full}>{children}</div>;
  const note = status?.error || (status?.ok ? 'Saved' : hint);
  return <div className={s.row} data-off={disabled || undefined}>
    {tip
      ? <Tooltip label={tip} multiline w={340} position="top-start" events={{ hover: true, focus: true, touch: true }}>
        <label className={s.label} data-tip tabIndex={0}>{label}</label></Tooltip>
      : <label className={s.label}>{label}</label>}
    <div className={s.control}><div className={s.field}>{children}</div>{action && <div className={s.action}>{action}</div>}</div>
    {(hint !== undefined || status?.error || status?.ok) && <Hint className={s.hint} tone={status?.error ? 'error' : status?.ok ? 'ok' : undefined}>{note}</Hint>}
  </div>;
}
