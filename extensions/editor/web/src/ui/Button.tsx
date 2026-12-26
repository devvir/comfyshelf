import type { ReactNode } from 'react';
import { Icon, type IconName } from './icons';

/**
 * A button. `tip` names it in a few words (shown on hover and read by screen readers). While `busy` it shows that it
 * is working and cannot be pressed again; it stays so until its action has finished.
 */
export function Button({ icon, children, tip, onClick, disabled, busy, tone = 'plain', active, label }: {
  icon?: IconName;
  children?: ReactNode;
  tip?: string;
  onClick?: () => void;
  disabled?: boolean;
  busy?: boolean;
  tone?: 'plain' | 'primary' | 'danger';
  active?: boolean;
  label?: string;
}) {
  return (
    <button
      type="button"
      className={`reel-btn reel-btn-${tone}${active ? ' reel-on' : ''}${busy ? ' reel-busy' : ''}`}
      onClick={onClick}
      disabled={disabled || busy}
      aria-label={label ?? tip}
      aria-pressed={active}
      data-tip={tip}
      aria-busy={busy}
    >
      {icon && <Icon name={icon} />}
      {children && <span>{children}</span>}
    </button>
  );
}
