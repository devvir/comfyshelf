// An image's or a video's name in the side panel (app/attributes/modules/core_name.py): what its owner calls it, or its
// hash while it has none. A double click or the button beside it edits it there; emptied, it is the hash again.
import type { ImageDetail } from '../../api/types';
import { copy, Group, IconButton, TitleEdit } from '../../ui';
import { useLookOnly } from '../access/AccessGate';
import { giveImages } from './Edit';

/** The attribute that is a file's name has a row of its own: it is shown with no value too. */
export const NAME = 'name';

export function Name({ d }: { d: ImageDetail }) {
  const name = String(d.attrs?.[NAME]?.value ?? ''), look = useLookOnly(), sha = d.making ? null : d.sha256;  // (a job's file has no hash yet)
  const none = <span className="muted">{sha ? `${sha.slice(0, 16)}…` : 'No name yet'}</span>;
  return <Group gap={6} component="span" wrap="nowrap" data-name>
    {look ? <span>{name || none}</span>
      : <TitleEdit key={d.id} value={name} unnamed={none} label="Name" button="Edit name" maxLength={120} title={sha ?? undefined} rename={v => void giveImages(NAME, [d], v || null)} />}
    {(name || sha) && <IconButton icon="copy" iconSize={14} size={22} label={name ? 'Copy name' : 'Copy hash'} onClick={() => copy(name || sha!, name ? 'Name' : 'Hash')} />}
  </Group>;
}
