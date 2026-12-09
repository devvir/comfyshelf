// A button by what it does: primary (the window's main action, amber), default, danger, ghost (a link-like
// action beside a field or in a toolbar) or quiet (grey, on top of an image). Sizes are Mantine's.
import { forwardRef, useEffect, useRef, useState } from 'react';
import { Button as MButton, type ButtonProps as MButtonProps } from '@mantine/core';

export type ButtonTone = 'primary' | 'default' | 'danger' | 'ghost' | 'quiet';
export type ButtonProps = Omit<MButtonProps, 'variant' | 'color'> & Omit<React.ComponentPropsWithoutRef<'button'>, keyof MButtonProps> & { tone?: ButtonTone };

const TONES: Record<ButtonTone, Partial<MButtonProps>> = {
  primary: { variant: 'filled' },
  default: { variant: 'default' },
  danger: { variant: 'light', color: 'red' },
  ghost: { variant: 'subtle', color: 'sky', size: 'compact-sm' },
  quiet: { variant: 'subtle', color: 'gray' },
};

/** A button whose action takes a moment (its onClick returns a promise) shows it is working until the action is
 * over, and takes no second press meanwhile: decided here, once, for every button. */
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button({ tone = 'default', onClick, loading, ...p }, ref) {
  const ghost = tone === 'ghost' ? { c: p.disabled ? 'dimmed' : 'sky.4' } : {};
  const [busy, setBusy] = useState(false), here = useRef(true);
  useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);
  const press = onClick && ((e: React.MouseEvent<HTMLButtonElement>) => {
    if (busy) return;
    const done = onClick(e) as unknown;
    if (done instanceof Promise) { setBusy(true); void done.catch(() => {}).finally(() => { if (here.current) setBusy(false); }); }
  });
  return <MButton ref={ref} {...TONES[tone]} {...ghost} {...p} onClick={press} loading={loading || busy} />;
});

/** The quiet action beside a field ("Auto", "Add LoRA", "Filter by this prompt"). */
export const GhostButton = forwardRef<HTMLButtonElement, Omit<ButtonProps, 'tone'>>(function GhostButton(p, ref) {
  return <Button ref={ref} tone="ghost" {...p} />;
});
