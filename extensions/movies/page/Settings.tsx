// The settings of a movie, and those new movies start with: the video model and the templates it uses, how it is written,
// every text a model is told, and what becomes of the scenes. Nothing of it has to be touched to make a movie.
import { useEffect, useState } from 'react';
import { ask, Button, call, createStore, Dialog, Dropdown, FormGrid, FormRow, Group, Hint, KeepOriginal, NumberField, openSettings, openTemplate, SectionTitle, setServer, SidebarLayout, Suggest, TagsField, TemplateMemory, TemplateSettings, TextArea,
  TextsEditor, toast, toastError, Toggle, useServer, useTemplate, type OwnTexts, type SidebarPage } from 'comfyshelf';
import { AskingButton, AskedButton } from './Asked';
import { chooseWriter, chosenWriter, defaultsPath, makerOf, readyWay, templatesPath, useChoices, useWriters, type Writing } from './movies';
import { Preset } from './Preset';
import type { Brief, Choices, Defaults, From, Movie, SceneTemplate } from './types';
import s from './Movie.module.css';

const SHAPES = [{ id: 'wide', label: 'Wide, 16:9' }, { id: 'tall', label: 'Tall, 9:16' }, { id: 'square', label: 'Square' }, { id: 'classic', label: 'Classic, 4:3' }, { id: 'cinema', label: 'Cinema, 21:9' }];
const PACES = [{ id: 'calm', label: 'Calm', tip: 'Few cuts, long shots' }, { id: 'normal', label: 'Normal' }, { id: 'fast', label: 'Fast', tip: 'Many cuts, short shots' }, { id: 'take', label: 'No cuts', tip: 'The camera moves instead: people and places stay the same' }];
const FREEDOM = [{ value: '', label: 'Fill in what is missing' }, { value: 'close', label: 'As few as possible' }, { value: 'free', label: 'Improve it freely' }];
const HELP = [{ value: '', label: 'Automatic' }, { value: 'full', label: 'Detailed notes' }, { value: 'light', label: 'Name of the type only' }];
const SPOKEN = ['English', 'Spanish', 'French', 'German', 'Italian', 'Portuguese', 'Chinese', 'Japanese', 'Korean', 'Russian', 'Arabic', 'Hindi'];
const STARTS: { from: From; label: string; tip: string }[] = [
  { from: 'refs', label: "From the cast's pictures", tip: 'Makes the scenes with somebody or some place that has a picture. Only templates that take several pictures and make scenes are listed.' },
  { from: 'words', label: 'From text', tip: 'Makes the scenes where nobody has a picture.' },
  { from: 'still', label: 'From a first picture', tip: 'Makes the scenes given a first picture.' }];

/** What is set: a movie's own, or what new ones start with. */
interface Set_ { value: Defaults; change: (x: Partial<Defaults>) => void; all: Choices | undefined; w?: Writing; movie?: Movie }

function Video({ value: v, change, all, movie }: Set_) {
  const now = makerOf(all, v.path), b = v.brief, set = (x: Partial<Brief>) => change({ brief: { ...b, ...x } }), most = Math.min(60, now?.maker.most ?? 60);
  return <FormGrid>
    <FormRow label="Model" tip="The video model that makes the scenes. The script is the same for all of them: each is told it the way it was taught." hint={now?.maker.tip ?? 'The first of these models that is already downloaded.'}>
      <Dropdown data={all?.makers.map(m => ({ value: m.id, label: m.label })) ?? []} value={now?.maker.id ?? null} auto={movie ? undefined : 'Automatic'} aria-label="Model"
        onChange={async id => { const m = all?.makers.find(x => x.id === id); if (m) { const way = await readyWay(m); change({ path: way.path, settings: {}, longest: Math.min(v.longest, m.most), brief: { ...b, templates: {} } }); } else change({ path: '', settings: {} }); }} /></FormRow>
    {!!now && now.maker.ways.length > 1 && <FormRow label="Version" tip="A faster one to try the movie with, or the full one. Changing it makes every scene again.">
      <Dropdown data={now.maker.ways.map(x => ({ value: x.path, label: x.label }))} value={now.way.path} onChange={path => change({ path, settings: {} })} aria-label="Version" /></FormRow>}
    <FormRow label="Shape" tip="How wide the picture is for its height. Custom: two numbers, such as 3:2. A scene that starts from a picture has the picture's shape.">
      <Preset label="Shape" size="sm" none="Default of the model" options={SHAPES} value={b.shape} onChange={shape => set({ shape })} text={b.shape_text} onText={shape_text => set({ shape_text })} placeholder="3:2" /></FormRow>
    <FormRow label="Longest scene" tip="How long a scene may be. A longer scene keeps its people, place and voices together for longer, but takes more memory, and may be longer than the model was made for.">
      <NumberField kind="int" min={Math.min(5, most)} max={most} suffix=" s" value={Math.min(v.longest, most)} onChange={x => typeof x === 'number' && x >= Math.min(5, most) && change({ longest: Math.min(most, x) })} aria-label="Longest scene" /></FormRow>
    <FormRow label="Rules for every scene" tip="Added to the prompt of every scene, to keep the video model from its usual mistakes, such as people who walk backwards. Say what should happen, not what should not: MiniMax H3 has no negative prompt. Leave it empty to add nothing."
      action={b.rules != null && <Button size="compact-xs" onClick={() => set({ rules: null })}>Reset</Button>}>
      <TextArea minRows={2} maxRows={8} value={b.rules ?? all?.rules ?? ''} onChange={rules => set({ rules })} aria-label="Rules for every scene" /></FormRow>
    <FormRow label="Background music" tip="Lets the video model add music to each scene. The music changes from one scene to the next. Leave it off to add one track over the whole movie in the video editor.">
      <Toggle checked={v.music} onChange={music => change({ music })} label="Background music" /></FormRow>
    {now?.maker.official && <FormRow label="Structured prompts" tip={`Writes the prompt of each scene in the format ${now.maker.label} was trained with: who is in each picture, each shot with its time, then the sounds. Off: each scene is described in plain sentences.`}>
      <Toggle checked={v.official} onChange={official => change({ official })} label="Structured prompts" /></FormRow>}
    <FormRow full><SectionTitle>Joined movie</SectionTitle></FormRow>
    <FormRow label="Scenes in the gallery" tip="Off: once the movie is finished, its scenes are kept with it as artifacts and leave the gallery. On: they stay in the gallery too.">
      <Toggle checked={b.scenes === 'gallery'} onChange={on => set({ scenes: on ? 'gallery' : '' })} label="Scenes in the gallery" /></FormRow>
    <FormRow label="Movie tags" tip="Given to the movie when it is joined for the first time. Empty: none. A movie joined again keeps the tags and stars the one before had.">
      <TagsField value={b.movie_tags} onChange={movie_tags => set({ movie_tags })} aria-label="Movie tags" /></FormRow>
    <FormRow label="Scene tags" tip="Given to the video of each scene as it arrives in the gallery. Empty: none. Videos already there keep the tags they have.">
      <TagsField value={b.scene_tags} onChange={scene_tags => set({ scene_tags })} aria-label="Scene tags" /></FormRow>
    <KeepOriginal value={v.keep} onChange={keep => change({ keep })} label="Keep earlier versions" tip="When scenes change and the movie is joined again, the one before stays in the gallery. Off: it goes to the trash." />
  </FormGrid>;
}

/** The templates the scenes are made with: the model's own, or any other, and what each has to set. */
function Templates({ value: v, change, all, movie, w, leave }: Set_ & { leave: () => void }) {
  const { data } = useServer<Record<From, SceneTemplate[]>>(templatesPath, ['engine.nodes']), now = makerOf(all, v.path), own = v.brief.templates;
  const pick = (from: From, path: string) => { const { [from]: _, ...rest } = own; change({ brief: { ...v.brief, templates: path ? { ...rest, [from]: path } : rest } }); };
  const list = (from: From) => { const t = data?.[from] ?? [], entry = (x: SceneTemplate) => ({ value: x.path, label: x.title }), groups = [{ group: 'Yours', items: t.filter(x => x.mine).map(entry) }, { group: 'ComfyShelf', items: t.filter(x => !x.mine).map(entry) }]; return groups.filter(g => g.items.length); };
  const title = (from: From, path: string | null) => data?.[from].find(x => x.path === path)?.title;
  // its settings, as they are for a picture of the cast when it is made from them, else for one made from words
  const cast = w?.draft?.cast.flatMap(m => m.picture != null && m.thumb ? [m.picture] : []) ?? [], refs = own.refs ?? now?.way.refs, pictures = refs ? cast : [], path = pictures.length ? refs! : own.words ?? now?.way.words ?? '';
  const form = useTemplate(path, path ? pictures[0] ?? 0 : null, v.settings), changed = JSON.stringify(form.changed), longest = Math.max(5, ...(movie?.scenes.map(x => x.seconds) ?? []));
  useEffect(() => { if (changed !== JSON.stringify(v.settings) && form.data) change({ settings: JSON.parse(changed) as Record<string, unknown> }); }, [changed]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!now) return <Hint>Choose a video model first. Its templates are shown here.</Hint>;
  return <FormGrid>
    {STARTS.map(({ from, label, tip }) => { const its = now.way[from], used = own[from] ?? its; return <FormRow key={from} label={label} tip={tip}
      action={used && <Button size="compact-xs" onClick={() => { leave(); void openTemplate(used, { whole: true }); }}>Open in canvas</Button>}>
      <Dropdown data={list(from)} auto={its ? `${title(from, its) ?? now.maker.label} (default)` : 'None'} value={own[from] ?? ''} onChange={x => pick(from, x)} searchable aria-label={label} /></FormRow>; })}
    <FormRow full><Hint>To change one, open it in the canvas and save it as a template. Yours are then listed here. A template needs a box with a setting named Prompt, and one named Seconds to be as long as its scene.</Hint></FormRow>
    <FormRow full><SectionTitle>Settings of the template</SectionTitle></FormRow>
    {path ? <TemplateSettings form={form} without={['Prompt', 'Seconds']} /> : <FormRow full><Hint>{movie ? 'They are shown once somebody in the cast has a picture.' : 'They depend on the pictures of each movie, and are in its own settings.'}</Hint></FormRow>}
    {path && <FormRow full><TemplateMemory form={form} path={path} pictures={pictures.slice(0, 2)} values={{ Seconds: longest }} /></FormRow>}
  </FormGrid>;
}

function Written({ value: v, change, w, movie, leave }: Set_ & { leave: () => void }) {
  const b = v.brief, set = (x: Partial<Brief>) => change({ brief: { ...b, ...x } }), { data: writers } = useWriters(), [chosen, setChosen] = useState(chosenWriter), here = writers?.filter(x => x.here) ?? [];
  return <FormGrid>
    <FormRow label="Language model" tip="The model that writes. Larger ones follow long instructions better. Those of a language model server, such as Ollama, are listed too. A cloud model answers without waiting for a card, and your story is sent to that service."
      action={<Button size="compact-xs" onClick={() => { leave(); openSettings('ComfyUI'); }}>Model settings...</Button>}>
      <Dropdown data={here.map(x => ({ value: x.file, label: x.label }))} value={(here.find(x => x.file === chosen) ?? here.find(x => !x.cloud))?.file ?? null} onChange={x => { setChosen(x); chooseWriter(x); }} placeholder="None is installed" aria-label="Language model" /></FormRow>
    <FormRow label="Pace" tip="How often it cuts. Custom: say it in your own words.">
      <Preset label="Pace" size="sm" none="Default of the type" options={PACES} value={b.pace} onChange={pace => set({ pace })} text={b.pace_text} onText={pace_text => set({ pace_text })} placeholder="Slow at first, frantic by the end" /></FormRow>
    <FormRow label="Changes to the story" tip="How much the language model may add to your story. A film shows things a story leaves out, such as how somebody gets there or what they say when they fall.">
      <Dropdown data={FREEDOM.slice(1)} auto={FREEDOM[0].label} value={b.freedom} onChange={freedom => set({ freedom })} aria-label="Changes to the story" /></FormRow>
    <FormRow label="Language of the dialogue" tip="The language people speak in the movie. Leave it empty to use the language of the story.">
      <Suggest value={b.speech} data={SPOKEN} onChange={speech => set({ speech })} placeholder="Same as the story" aria-label="Language of the dialogue" /></FormRow>
    <FormRow label="Language of the script" tip="The language the shots are described in. Video models follow English best. The dialogue is not affected.">
      <Dropdown data={[{ value: 'en', label: 'English' }, { value: 'story', label: 'Same as the story' }]} value={v.language} onChange={language => change({ language })} aria-label="Language of the script" /></FormRow>
    <FormRow label="Notes on the type" tip="What the language model is told about the type of movie, such as how a horror film builds tension. A small model writes better with detailed notes. A large one already knows, and writes better without. Automatic: detailed notes for models under 20 billion parameters.">
      <Dropdown data={HELP.slice(1)} auto={HELP[0].label} value={b.help} onChange={help => set({ help })} aria-label="Notes on the type" /></FormRow>
    {w && movie && <FormRow full><Group gap="xs"><AskingButton w={w} /><AskedButton movie={movie} /></Group></FormRow>}
  </FormGrid>;
}

const WRITER = ['movies.writer', 'movies.choices', 'movies.models', 'movies.kinds'], WORDING = ['movies.said', 'movies.gestures', 'movies.camera', 'movies.styles', 'movies.forms'];

/** One window for both. */
function All({ title, reach, opened, onClose, foot, ...x }: Set_ & { title: string; reach: string /* what a change here reaches, beside the title */; opened: boolean; onClose: () => void; foot?: React.ReactNode }) {
  const [page, setPage] = useState('video');
  const own: OwnTexts | undefined = x.movie && { label: 'This movie', all: 'Every movie', values: x.value.brief.texts, onChange: texts => x.change({ brief: { ...x.value.brief, texts } }),
    says: { own: 'A change here is for this movie only. Reset puts back what every movie uses.', all: 'A change here is for every movie you have and every new one. A movie with a text of its own keeps that text.' } };
  const shared = x.movie ? undefined : 'These texts are shared by every movie you have and every new one. A movie can have texts of its own, in its own settings.';
  const pages: SidebarPage[] = [
    { key: 'video', label: 'Video', icon: 'video', content: <Video {...x} /> },
    { key: 'templates', label: 'Templates', icon: 'canvas', content: <Templates {...x} leave={onClose} /> },
    { key: 'writing', label: 'Writing', icon: 'edit', content: <Written {...x} leave={onClose} /> },
    { key: 'instructions', label: 'Instructions', icon: 'log', content: <div className={s.texts}><TextsEditor of="movies" sets={WRITER} own={own} note={shared} tools={x.w && <AskingButton w={x.w} />} /></div> },
    { key: 'wording', label: 'Prompt wording', icon: 'palette', content: <div className={s.texts}><TextsEditor of="movies" sets={WORDING} own={own} note={shared} /></div> }];
  return <Dialog opened={opened} onClose={onClose} title={title} subtitle={reach} size={1080} flush>
    <SidebarLayout pages={pages.map(p => ({ ...p, content: opened && p.key === page ? p.content : null }))} value={page} onChange={setPage} />
    <div className={s.foot}>{foot}<span className={s.space} /><Button tone="primary" onClick={onClose}>Done</Button></div>
  </Dialog>;
}

export function Settings({ w, movie, opened, onClose }: { w: Writing; movie: Movie; opened: boolean; onClose: () => void }) {
  const d = w.draft!, value: Defaults = { look: d.look, language: d.language, path: d.path, settings: d.settings, music: d.music, keep: d.keep, longest: d.longest, official: d.official, brief: d.brief };
  const keep = async () => {
    if (!await ask({ title: 'Start new movies with these settings?', action: 'Use for new movies',
      message: 'New movies will start with the video model, the templates and the writing settings of this movie. What this movie is after, its length and its own instructions stay with this movie. Movies you already have do not change.' })) return;
    // what belongs to this movie alone stays with it: its story's tone and length, and its texts
    const said = { ...value, look: '', brief: { ...value.brief, tone: '', seconds: null, texts: {} } };
    try { setServer(defaultsPath, await call<Defaults>('PUT', defaultsPath, said)); toast('New movies start with these settings.'); } catch (e) { toastError(e); }
  };
  return <All title="Movie settings" reach={`Only ${d.title.trim() || 'this movie'} changes`} opened={opened} onClose={onClose} value={value} change={w.change} all={useChoices()} w={w} movie={movie}
    foot={<Button size="compact-sm" title="New movies start with the video model, the templates and the writing settings of this movie" onClick={() => void keep()}>Use for new movies...</Button>} />;
}

// ---- what new movies start with: opened from the menu of Movies and from its first page
const useOpen = createStore<{ open: boolean }>(() => ({ open: false }));
export const openDefaults = () => useOpen.setState({ open: true });
export const closeDefaults = () => useOpen.setState({ open: false });

export function DefaultSettings() {
  const { open } = useOpen(), all = useChoices(), { data } = useServer<Defaults & { own: boolean }>(open ? defaultsPath : null, ['x.movies.changed']), [edits, setEdits] = useState<Partial<Defaults>>({});
  const value = data && { ...data, ...edits };
  const save = async (next: Defaults) => { try { setServer(defaultsPath, await call<Defaults>('PUT', defaultsPath, next)); } catch (e) { toastError(e); } };
  useEffect(() => {
    if (!value || !Object.keys(edits).length) return;
    const t = setTimeout(() => void save(value).then(() => setEdits({})), 500);
    return () => clearTimeout(t);
  }, [edits]);  // eslint-disable-line react-hooks/exhaustive-deps
  const close = () => { if (value && Object.keys(edits).length) void save(value).then(() => setEdits({})); closeDefaults(); };
  const reset = async () => {
    if (!await ask({ title: 'Reset the settings for new movies?', message: 'New movies will start with the settings ComfyShelf came with. Movies you already have stay as they are.', action: 'Reset' })) return;
    try { setServer(defaultsPath, await call<Defaults>('DELETE', defaultsPath)); setEdits({}); } catch (e) { toastError(e); }
  };
  if (!value) return null;
  return <All title="Settings for new movies" reach="Movies you already have do not change" opened={open} onClose={close} value={value} change={x => setEdits(e => ({ ...e, ...x }))} all={all}
    foot={<Button size="compact-sm" disabled={!data?.own} onClick={() => void reset()}>Reset</Button>} />;
}
