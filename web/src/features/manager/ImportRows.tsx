// What bringing in a ComfyUI install would bring: its models and images (linked or copied), workflows, node packs.
import type { components } from '../../api/schema';
import { KeyValues } from '../../ui';

type Check = components['schemas']['ImportCheck'];

const files = (n: number | null | undefined, size: string | null | undefined) => `${n ?? 0} files${size ? `, ${size}` : ''}`;

/** How models or images come over: the same files (same disk), or copies. */
const how = (mode: string, free?: string | null) => mode === 'link' ? 'linked, no extra space used' : `copied${free ? `, ${free} free` : ''}`;

export function ImportRows({ c }: { c: Check }) {
  return <KeyValues rows={[
    ['Models', c.models === 'none' ? 'none' : `${files(c.models_files, c.models_size)} · ${how(c.models, c.free)}`],
    ['Images and videos', c.images === 'none' ? 'none' : `${files(c.images_files, c.images_size)} · ${how(c.images, c.free)}`],
    ['Workflows', String(c.workflows)],
    ['Node packs', String(c.packs)],
  ]} />;
}
