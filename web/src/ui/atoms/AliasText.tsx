// A prompt alias, its category ("category/name") dimmed.
import { aliasParts } from '../../lib/format';

export function AliasText({ alias, className }: { alias: string | null | undefined; className?: string }) {
  const [cat, name] = aliasParts(alias);
  return <span className={className}>{cat && <span className="alias-cat">{cat}</span>}{name}</span>;
}
