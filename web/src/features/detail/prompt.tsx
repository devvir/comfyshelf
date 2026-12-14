// A prompt in the side panel: its hash (a click focuses it in the gallery), its two texts, and the filters by it.
import { Group, Text } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { shortHash } from '../../lib/format';
import { focusOn, ui } from '../../store/ui';
import { AliasText, Button, Clickable, IconButton, KeyValues, Tag, TextBlock, copy, toast } from '../../ui';
import { axisLabel } from '../../lib/compare';
import { setFilters } from '../gallery/actions';
import { useGalleryPage } from '../gallery/useGallery';

/** Positive and negative, each under its own small label. */
export const Prompts = ({ positive, negative }: { positive: string; negative: string }) => <>
  <Text size="xs" c="dimmed" mt={8} mb={4}>Positive</Text><TextBlock maxHeight="50vh">{positive}</TextBlock>
  <Text size="xs" c="dimmed" mt={8} mb={4}>Negative</Text><TextBlock maxHeight="50vh">{negative}</TextBlock>
</>;

/** The prompt's hash (focus it in the gallery), copy, and its alias (unless an alias field follows: alias undefined). */
export function HashRow({ hash, alias }: { hash: string; alias?: string | null }) {
  const show = () => {
    const nav = useGalleryPage.getState().nav;
    if (!nav.some(p => p.hash === hash)) return toast(ui().mode === 'compare' ? `This prompt has only one ${axisLabel(ui().x)}, so the Matrix has nothing to show.` : 'This prompt is hidden by the current filters.');
    focusOn({ focus: hash });
  };
  return <Group gap={6}>
    <Clickable className="hash" title="Show this prompt" onClick={show}>#{hash.slice(0, 8)}</Clickable>
    <IconButton icon="copy" iconSize={15} size="sm" label="Copy hash" onClick={() => copy(shortHash(hash), 'Hash')} />
    {alias ? <AliasText alias={alias} className="alias" /> : alias === null && <Tag>unnamed</Tag>}
  </Group>;
}

/** An image's prompt: what the Prompt group shows. */
export function PromptOf({ d }: { d: ImageDetail }) {
  return <>
    {d.prompt_hash && <KeyValues rows={[['hash', <HashRow key="h" hash={d.prompt_hash} />]]} />}
    <Prompts positive={d.positive || d.parse_error || '—'} negative={d.negative || '—'} />
    {d.prompt_hash && <Group gap={6} mt="sm">
      <Button size="compact-sm" onClick={() => setFilters({ ...ui().f, prompt: [d.prompt_hash!] })}>Filter by this prompt</Button>
      {d.prompt_alias && <Button size="compact-sm" onClick={() => setFilters({ ...ui().f, prompt: ['alias:' + d.prompt_alias] })}>Filter by “{d.prompt_alias}”</Button>}
    </Group>}
  </>;
}
