import { useEffect, useState } from 'react';
import { findClip, fraction, mediaName, num, timecode } from '../model';
import { useEditor, useEditorState } from '../state/context';
import { rateOf } from '../state/selectors';
import { Button } from '../ui/Button';
import { NumberField } from '../ui/NumberField';
import { Select } from '../ui/Select';
import { Slider } from '../ui/Slider';
import { Toggle } from '../ui/Toggle';
import { EffectForm } from './EffectForm';

const SPEEDS = [0.25, 0.5, 1, 1.5, 2, 4];

export function ClipPanel({ id }: { id: string }) {
  const e = useEditor();
  const clip = useEditorState((s) => (s.shown ? findClip(s.shown, id)?.clip ?? null : null));
  const track = useEditorState((s) => (s.shown ? findClip(s.shown, id)?.track ?? null : null));
  const caps = useEditorState((s) => s.caps);
  const rate = useEditorState((s) => rateOf(s.shown));
  const jobs = useEditorState((s) => s.jobs);
  const [sensitivity, setSensitivity] = useState(0.5);
  const [shotsJob, setShotsJob] = useState<string | null>(null);
  const shots = shotsJob ? jobs[shotsJob] : undefined;

  useEffect(() => {  // shots found: the clip is split at them, as one step to undo
    if (!shots || shots.state === 'waiting' || shots.state === 'running') return;
    setShotsJob(null);
    if (shots.state !== 'done') return e.actions.say(shots.error ?? 'Shots could not be found.', 'error');
    const at = (shots.result as number[]) ?? [];
    if (!at.length) return e.actions.say('No change of shot was found in the clip.');
    e.actions.edit([{ edit: 'split_many', clip: id, at }]);
    e.actions.say(`The clip was split at ${at.length} change${at.length === 1 ? '' : 's'} of shot.`);
  }, [shots, e, id]);

  if (!clip || !track) return null;
  const speed = num(clip.speed);
  const name = e.host.mediaName?.(clip.media) ?? mediaName(clip.media);
  const fits = (applies: string) => applies === 'any' || (applies === 'video' ? track.kind === 'video' && clip.facts.kind !== 'audio' : clip.facts.has_audio);
  const picks: string[] = e.host.picks ?? ['video', 'audio', 'picture'];
  const suppliable = (k: { params: { type: string; accepts: string }[] }) =>
    k.params.every((p) => p.type !== 'media' || (!!e.host.pickMedia && picks.includes(p.accepts || 'video')));
  const kinds = (caps?.effects ?? []).filter((k) => fits(k.applies_to) && suppliable(k));
  const from = num(clip.source_in);
  const span = (clip.length * speed) / rate;
  const replace = async () => {
    const [media] = (await e.host.pickMedia?.(track.kind === 'audio' ? 'audio' : 'any', false)) ?? [];
    if (media) e.actions.edit([{ edit: 'replace', clip: clip.id, media }]);
  };
  const findShots = async () => {
    try {
      const job = await e.client.findShots(e.store.get().doc!.project.id, clip.id, sensitivity);
      e.actions.track(job);
      setShotsJob(job.id);
    } catch (err) {
      e.actions.say(err instanceof Error ? err.message : String(err), 'error');
    }
  };
  return (
    <div className="reel-panel">
      <h3 title={clip.media}>{name}</h3>
      <p className="reel-dim">
        {timecode(clip.length, rate)} on the timeline · {speed === 0
          ? `held frame at ${timecode(Math.round(from * rate), rate)}`
          : `source ${timecode(Math.round(from * rate), rate)} to ${timecode(Math.round((from + span) * rate), rate)}`}
      </p>
      {speed !== 0 && <>
      <div className="reel-speeds" role="group" aria-label="Speed">
        <NumberField label="Speed" tip="How fast the clip plays. 2 is twice as fast and half as long; 0.5 is slow motion."
          value={Number(speed.toFixed(3))} min={0.05} max={20} step={0.05} suffix="×"
          onChange={(v) => e.actions.edit([{ edit: 'speed', clip: clip.id, speed: fraction(v), ripple: e.store.get().ripple }])} />
        {SPEEDS.map((v) => (
          <Button key={v} tip={`${v}× speed`} active={Math.abs(speed - v) < 1e-9}
            onClick={() => e.actions.edit([{ edit: 'speed', clip: clip.id, speed: fraction(v), ripple: e.store.get().ripple }])}>{`${v}×`}</Button>
        ))}
      </div>
      {clip.facts.kind !== 'image' && (
        <Toggle label="Reverse" tip="Plays the clip backwards. It shows the same part of its source for as long." value={clip.reversed}
          onChange={() => e.actions.edit([{ edit: 'reverse', clip: clip.id }])} />
      )}
      </>}
      <div className="reel-row-buttons">
        {e.host.pickMedia && <Button tip="Show other media in this clip's place" onClick={() => void replace()}>Replace…</Button>}
      </div>
      {clip.facts.kind === 'video' && (
        <div className="reel-group">
          <Slider label="Shot sensitivity" tip="Higher finds subtler changes of shot; lower finds only clear cuts." value={sensitivity} min={0} max={1} step={0.05}
            onChange={setSensitivity} />
          <Button icon="scissors" tip="Split the clip at every change of shot" busy={!!shotsJob} onClick={() => void findShots()}>
            {shots ? `Finding shots ${Math.round(shots.progress * 100)}%` : 'Split at shots'}
          </Button>
        </div>
      )}
      <h4>Effects</h4>
      {clip.effects.map((fx, i) => (
        <EffectForm key={fx.id} clip={clip.id} effect={fx} kind={caps?.effects.find((k) => k.name === fx.kind)} first={i === 0} last={i === clip.effects.length - 1} index={i} />
      ))}
      {kinds.length > 0 && (
        <Select label="Add effect" value={'' as string} options={[{ value: '', label: 'Choose…' }, ...kinds.map((k) => ({ value: k.name, label: k.label }))]}
          onChange={(kind) => kind && e.actions.edit([{ edit: 'add_effect', clip: clip.id, kind, params: {} }])} />
      )}
    </div>
  );
}
