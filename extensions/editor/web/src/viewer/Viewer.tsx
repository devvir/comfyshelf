import { useEffect, useRef, useState } from 'react';
import { timecode } from '../model';
import { playPause, seek, step, toCut } from '../state/commands';
import { useEditor, useEditorState } from '../state/context';
import { rateOf } from '../state/selectors';
import { Button } from '../ui/Button';
import { Frame } from './Frame';
import { TimeField } from './TimeField';

/** Preview widths: few, so sections rendered at one serve every window size near it. */
const WIDTHS = [320, 480, 640, 960, 1280, 1920];

export function Viewer() {
  const e = useEditor();
  const doc = useEditorState((s) => s.doc);
  const playing = useEditorState((s) => s.playing);
  const playhead = useEditorState((s) => s.playhead);
  const box = useRef<HTMLDivElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const [width, setWidth] = useState(640);
  const [waiting, setWaiting] = useState(false);
  const rate = rateOf(doc?.project ?? null);

  useEffect(() => {  // the preview's width follows the viewer's, in a few steps
    const el = box.current;
    if (!el) return;
    const fit = () => {
      const want = el.clientWidth * (window.devicePixelRatio || 1);
      setWidth(WIDTHS.find((w) => w >= want) ?? WIDTHS[WIDTHS.length - 1]);
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {  // playing: the sections of the preview, from the playhead; an edit meanwhile reloads them
    const v = video.current;
    if (!playing || !v || !doc) return;
    let stop = false;
    let hls: { destroy(): void } | null = null;
    let frame = 0;
    const from = e.store.get().playhead / rate;
    const url = e.client.playlist(doc.project.id, Math.min(width, doc.project.width), doc.revision, doc.look);
    const follow = () => {
      if (stop) return;
      if (!v.paused) e.store.set({ playhead: Math.min(doc.duration - 1, Math.round(v.currentTime * rate)) });
      frame = requestAnimationFrame(follow);
    };
    const begin = () => { v.currentTime = from; void v.play().catch(() => undefined); setWaiting(false); };
    setWaiting(true);
    v.onended = () => e.store.set({ playing: false });
    v.onwaiting = () => setWaiting(true);
    v.onplaying = () => setWaiting(false);
    void (async () => {
      if (v.canPlayType('application/vnd.apple.mpegurl')) {
        v.src = url;
        v.onloadedmetadata = begin;
      } else {
        const { default: Hls } = await import('hls.js');
        if (stop) return;
        const h = new Hls({ maxBufferLength: 10, backBufferLength: 10, startPosition: from });
        hls = h;
        h.on(Hls.Events.ERROR, (_ev, data) => {
          if (data.fatal) { e.actions.say('The preview could not be played.', 'error'); e.store.set({ playing: false }); }
        });
        h.on(Hls.Events.MANIFEST_PARSED, begin);
        h.loadSource(url);
        h.attachMedia(v);
      }
      frame = requestAnimationFrame(follow);
    })();
    return () => {
      stop = true;
      cancelAnimationFrame(frame);
      v.pause();
      hls?.destroy();
      v.removeAttribute('src');
      v.load();
      setWaiting(false);
    };
    // the playhead is read once at the start (from the store): while playing, the video moves it
  }, [playing, doc?.revision, doc?.look, doc?.project.id, width, rate, e]);

  const end = Math.max(0, (doc?.duration ?? 1) - 1);
  return (
    <section className="reel-viewer">
      <div className="reel-screen" ref={box} style={{ aspectRatio: doc ? `${doc.project.width} / ${doc.project.height}` : '16 / 9' }}>
        <video ref={video} playsInline hidden={!playing} />
        {!playing && doc && doc.duration > 0 && (
          <Frame src={e.client.frame(doc.project.id, Math.min(playhead, end), Math.min(width, doc.project.width), doc.revision, doc.look)} />
        )}
        {doc && doc.duration === 0 && <p className="reel-empty">The timeline is empty. Add media to start.</p>}
        {playing && waiting && <span className="reel-spinner reel-over" aria-label="Loading the preview" />}
      </div>
      <div className="reel-transport">
        <Button icon="first" tip="To the start" onClick={() => seek(e, 0)} />
        <Button icon="prevCut" tip="Cut before (↑)" onClick={() => toCut(e, -1)} />
        <Button icon="back" tip="One frame back (←)" onClick={() => step(e, -1)} />
        <Button icon={playing ? 'pause' : 'play'} tip={playing ? 'Pause (Space)' : 'Play (Space)'} disabled={!doc?.duration} onClick={() => playPause(e)} />
        <Button icon="forward" tip="One frame on (→)" onClick={() => step(e, 1)} />
        <Button icon="nextCut" tip="Next cut (↓)" onClick={() => toCut(e, 1)} />
        <Button icon="last" tip="To the end" onClick={() => seek(e, end)} />
        <SaveFrame />
        <span className="reel-time"><TimeField /> <span className="reel-dim">/ {timecode(doc?.duration ?? 0, rate)}</span></span>
      </div>
    </section>
  );
}

/** The frame under the playhead, at the project's full size, as a picture of its own in the host's library. */
function SaveFrame() {
  const e = useEditor();
  const doc = useEditorState((s) => s.doc);
  const [saving, setSaving] = useState(false);
  const save = async () => {
    if (!doc) return;
    setSaving(true);
    try {
      const { media } = await e.client.saveFrame(doc.project.id, e.store.get().playhead);
      if (e.host.onFrameSaved) e.host.onFrameSaved(media);  // a host that says so itself: said once
      else e.actions.say('The frame was saved as a picture.');
    } catch (err) {
      e.actions.say(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      setSaving(false);
    }
  };
  return <Button icon="camera" tip="Save this frame as a picture" disabled={!doc?.duration} busy={saving} onClick={() => void save()} />;
}
