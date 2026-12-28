// A prompt in the side panel: its hash (a click focuses it in the gallery), its two texts, and the filters by it.
import { useEffect, useState } from 'react';
import { Group, Pager, Text } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { shortHash } from '../../lib/format';
import { focusOn, ui } from '../../store/ui';
import { AliasText, Button, Clickable, IconButton, KeyValues, Tag, TextBlock, copy, toast } from '../../ui';
import { axisLabel } from '../../lib/compare';
import { setFilters } from '../gallery/actions';
import { useGalleryPage } from '../gallery/useGallery';

/** One of the two texts under its small label, with a button that copies all of it (none for a text that is not there). */
const One = ({ name, text }: { name: string; text: string }) => <>
  <Group gap={6} mt={8} mb={4}>
    <Text size="xs" c="dimmed">{name}</Text>
    {text.trim() && text !== '—' && <IconButton icon="copy" iconSize={15} size="sm" label={`Copy the ${name.toLowerCase()} prompt`} onClick={() => copy(text, 'Prompt')} />}
  </Group>
  <TextBlock maxHeight="50vh">{text}</TextBlock>
</>;

/** Positive and negative, each under its own small label. */
export const Prompts = ({ positive, negative }: { positive: string; negative: string }) => <>
  <One name="Positive" text={positive} /><One name="Negative" text={negative} />
</>;

/** One of a workflow's prompts at a time: "‹ 2 of 3 · Second pass ›" (the side panel, New task). */
export const PromptPager = ({ at, names, onChange }: { at: number; names: string[]; onChange: (i: number) => void }) =>
  <Group mt={8} wrap="nowrap"><Pager size={26} what="prompt" canPrev={at > 0} canNext={at < names.length - 1} onPrev={() => onChange(at - 1)} onNext={() => onChange(at + 1)}
    label={<Text size="sm" truncate><Text span size="xs" c="dimmed">{at + 1} of {names.length} · </Text>{names[at]}</Text>} /></Group>;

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

/** A file's own hash, cut short, with a button that copies all of it (the gallery's search finds the file by it). */
export const FileHash = ({ sha }: { sha: string }) => <Group gap={6} component="span">
  <span title={sha}>{sha.slice(0, 16)}…</span>
  <IconButton icon="copy" iconSize={15} size="sm" label="Copy the file's hash" onClick={() => copy(sha, 'Hash')} />
</Group>;

/** An image's prompt: what the Prompt group shows. A workflow with more than one prompt (two passes, a video's
 *  parts, a face fix's own) shows one at a time, by name, the main one first. */
export function PromptOf({ d }: { d: ImageDetail }) {
  const [at, setAt] = useState(0);
  const many = d.prompts ?? [], i = Math.min(at, Math.max(0, many.length - 1)), other = i > 0 ? many[i] : null;
  useEffect(() => setAt(0), [d.id]);  // another image: its main prompt
  return <>
    {d.prompt_hash && <KeyValues rows={[['hash', <HashRow key="h" hash={d.prompt_hash} />]]} />}
    {many.length > 1 && <PromptPager at={i} names={many.map(p => p.label)} onChange={setAt} />}
    {other ? <Prompts positive={other.positive || '—'} negative={other.negative || '—'} />
      : <Prompts positive={d.positive || d.parse_error || '—'} negative={d.negative || '—'} />}
    {d.prompt_hash && <Group gap={6} mt="sm">
      <Button size="compact-sm" onClick={() => setFilters({ ...ui().f, prompt: [d.prompt_hash!] })}>Filter by this prompt</Button>
      {d.prompt_alias && <Button size="compact-sm" onClick={() => setFilters({ ...ui().f, prompt: ['alias:' + d.prompt_alias] })}>Filter by “{d.prompt_alias}”</Button>}
    </Group>}
  </>;
}
