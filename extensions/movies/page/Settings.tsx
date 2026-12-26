// The rest of what can be said of a movie: the video model and its settings, how it is written, what becomes of it.
import { useEffect, useState } from 'react';
import { Button, Collapsible, Dialog, DialogBody, Dropdown, FormGrid, FormRow, Group, Hint, KeepOriginal, NumberField, SectionTitle, Suggest, TemplateMemory, TemplateSettings, TextArea, Toggle, useTemplate } from 'comfyshelf';
import { makerOf, readyWay, useChoices, type Writing } from './movies';
import { Preset } from './Preset';
import type { Brief, Movie } from './types';
import s from './Movie.module.css';

const SHAPES = [{ id: 'wide', label: 'Wide, 16:9' }, { id: 'tall', label: 'Tall, 9:16' }, { id: 'square', label: 'Square' }, { id: 'classic', label: 'Classic, 4:3' }, { id: 'cinema', label: 'Cinema, 21:9' }];
const PACES = [{ id: 'calm', label: 'Calm', tip: 'Few cuts, long shots' }, { id: 'normal', label: 'Normal' }, { id: 'fast', label: 'Fast', tip: 'Many cuts, short shots' }, { id: 'take', label: 'No cuts', tip: 'The camera moves instead: people and places stay the same' }];
const FREEDOM = [{ value: '', label: 'Fill in what is missing' }, { value: 'close', label: 'Stay close to the story' }, { value: 'free', label: 'Make it a better story' }];
const HELP = [{ value: '', label: 'By its size' }, { value: 'full', label: 'All of it' }, { value: 'light', label: 'Only the names' }];
const SPOKEN = ['English', 'Spanish', 'French', 'German', 'Italian', 'Portuguese', 'Chinese', 'Japanese', 'Korean', 'Russian', 'Arabic', 'Hindi'];

export function Settings({ w, movie, opened, onClose }: { w: Writing; movie: Movie; opened: boolean; onClose: () => void }) {
  const draft = w.draft!, { change } = w, all = useChoices(), now = makerOf(all, draft.path), b = draft.brief;
  const set = (x: Partial<Brief>) => change(d => ({ ...d, brief: { ...d.brief, ...x } }));
  // its settings, as they are for a picture of the cast when it is made from them, else for one made from words
  const pictures = now && !now.way.refs ? [] : draft.cast.flatMap(m => m.picture != null && m.thumb ? [m.picture] : []), path = pictures.length ? draft.path : now?.way.words ?? '';
  const form = useTemplate(path, path ? pictures[0] ?? 0 : null, movie.settings), changed = JSON.stringify(form.changed);
  useEffect(() => { if (changed !== JSON.stringify(draft.settings) && form.data) change({ settings: JSON.parse(changed) as Record<string, unknown> }); }, [changed]);  // eslint-disable-line react-hooks/exhaustive-deps
  const [more, setMore] = useState(false);
  const most = Math.min(60, now?.maker.most ?? 60), longest = Math.max(5, ...movie.scenes.map(x => x.seconds));
  return <Dialog opened={opened} onClose={onClose} title="Movie settings" size={620}>
    <DialogBody><FormGrid>
      <FormRow full><SectionTitle>Video</SectionTitle></FormRow>
      <FormRow label="Model" tip="The video model that makes the scenes. The script is the same for all of them: each is told it the way it was taught." hint={now?.maker.tip ?? ''}>
        <Dropdown data={all?.makers.map(m => ({ value: m.id, label: m.label })) ?? []} value={now?.maker.id ?? null} aria-label="Model"
          onChange={async id => { const m = all?.makers.find(x => x.id === id); if (m) { const way = await readyWay(m); change({ path: way.path, settings: {}, longest: Math.min(draft.longest, m.most) }); } }} /></FormRow>
      {!!now && now.maker.ways.length > 1 && <FormRow label="Version" tip="A faster one to try the movie with, or the full one. Changing it makes every scene again.">
        <Dropdown data={now.maker.ways.map(x => ({ value: x.path, label: x.label }))} value={now.way.path} onChange={v => change({ path: v, settings: {} })} aria-label="Version" /></FormRow>}
      <FormRow label="Shape" tip="How wide the picture is for its height. Custom: two numbers, such as 3:2. A scene that starts from a picture has the picture's shape.">
        <Preset label="Shape" size="sm" none="The model's own" options={SHAPES} value={b.shape} onChange={shape => set({ shape })} text={b.shape_text} onText={shape_text => set({ shape_text })} placeholder="3:2" /></FormRow>
      <FormRow label="Always" tip="What is said in every scene to keep the video model from its usual mistakes, such as people who walk backwards. Say what should happen: MiniMax H3 reads no list of what should not. Empty: nothing is said."
        action={b.rules != null && <Button size="compact-xs" onClick={() => set({ rules: null })}>Reset</Button>}>
        <TextArea minRows={2} maxRows={8} value={b.rules ?? all?.rules ?? ''} onChange={rules => set({ rules })} aria-label="Always" /></FormRow>
      {path ? <FormRow full><Collapsible title={`Settings of ${now?.maker.label ?? 'the template'}`} open={more} onToggle={() => setMore(!more)}><FormGrid><TemplateSettings form={form} without={['Prompt', 'Seconds']} /></FormGrid></Collapsible></FormRow> : <FormRow full><Hint>The template's settings are shown once somebody in the cast has a picture.</Hint></FormRow>}
      <FormRow label="Longest scene" tip="How long a scene may be. A longer scene keeps its people, place and voices together for longer, but takes more memory, and may be longer than the model was made for.">
        <NumberField kind="int" min={Math.min(5, most)} max={most} suffix=" s" value={Math.min(draft.longest, most)} onChange={v => typeof v === 'number' && v >= Math.min(5, most) && change({ longest: Math.min(most, v) })} aria-label="Longest scene" /></FormRow>
      <FormRow label="Music" tip="Lets each scene have background music of its own. The music of one scene does not go on in the next, so without it one track can be laid over the whole movie in the video editor.">
        <Toggle checked={draft.music} onChange={v => change({ music: v })} label="Each scene has its own" /></FormRow>
      {now?.maker.official && <FormRow label="Told as" tip={`${now.maker.label} was taught with prompts of a fixed form: who is in each picture, each shot with its time, then the sounds. Off: the scenes are told in plain sentences.`}>
        <Toggle checked={draft.official} onChange={v => change({ official: v })} label={`${now.maker.label}'s own form`} /></FormRow>}
      <FormRow full><SectionTitle>Writing</SectionTitle></FormRow>
      <FormRow label="Pace" tip="How often it cuts. Custom: say it in your own words.">
        <Preset label="Pace" size="sm" none="As its type asks" options={PACES} value={b.pace} onChange={pace => set({ pace })} text={b.pace_text} onText={pace_text => set({ pace_text })} placeholder="Slow at first, frantic by the end" /></FormRow>
      <FormRow label="Freedom" tip="How much the language model may add to your story. A film shows things a story leaves out: how somebody gets there, what they say when they fall.">
        <Dropdown data={FREEDOM.slice(1)} auto={FREEDOM[0].label} value={b.freedom} onChange={freedom => set({ freedom })} aria-label="Freedom" /></FormRow>
      <FormRow label="People speak" tip="The language of what people say. Empty: the language of the story.">
        <Suggest value={b.speech} data={SPOKEN} onChange={speech => set({ speech })} placeholder="The story's language" aria-label="People speak" /></FormRow>
      <FormRow label="Shots in" tip="The language the shots are written in. Video models follow English best. What somebody says stays in its own language.">
        <Dropdown data={[{ value: 'en', label: 'English' }, { value: 'story', label: 'The language of the story' }]} value={draft.language} onChange={v => change({ language: v })} aria-label="Shots in" /></FormRow>
      <FormRow label="Guidance" tip="How much the language model is told of the craft of this type of movie. A large one knows what a horror film is, and too much advice holds it back. A small one writes better with all of it.">
        <Dropdown data={HELP.slice(1)} auto={HELP[0].label} value={b.help} onChange={help => set({ help })} aria-label="Guidance" /></FormRow>
      <FormRow full><SectionTitle>Joined movie</SectionTitle></FormRow>
      <KeepOriginal value={draft.keep} onChange={v => change({ keep: v })} label="Keep earlier versions" tip="When scenes change and the movie is joined again, the one before stays in the gallery. Off: it goes to the trash." />
    </FormGrid>
      <Group justify="space-between" mt="md"><TemplateMemory form={form} path={path} pictures={pictures.slice(0, 2)} values={{ Seconds: longest }} /><span className={s.space} /><Button tone="primary" onClick={onClose}>Done</Button></Group></DialogBody>
  </Dialog>;
}
