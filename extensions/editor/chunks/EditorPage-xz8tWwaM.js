// Built from page/ (npm run extensions in web/). Change that, not this.
import { __commonJSMin } from "./rolldown-runtime-CIef-jNj.js";
import { API, ApiError, Client, pickMedia, require__given_comfyshelf, require__given_react, require_jsx_runtime } from "./shared-ConyuCd7.js";
// ../extensions/editor/web/src/host.ts
var import__given_react = require__given_react();
var import__given_comfyshelf = require__given_comfyshelf();
var DARK = {
	background: "#141518",
	surface: "#1c1e22",
	raised: "#262930",
	border: "#33363e",
	text: "#e8e9ec",
	dim: "#9a9ea8",
	accent: "#4c8dff",
	accentText: "#ffffff",
	danger: "#ff5c5c",
	video: "#3a5f9e",
	audio: "#3d7a5a",
	playhead: "#ff4d4d",
	font: "system-ui, -apple-system, \"Segoe UI\", Roboto, sans-serif",
	radius: "6px"
};
// ../extensions/editor/web/src/model.ts
function num(f) {
	if (!f) return 0;
	const [n, d] = f.split("/");
	return Number(n) / Number(d ?? 1);
}
/** "1:02.15": minutes, seconds and frames. */
function timecode(frame, rate) {
	const fps = Math.round(rate);
	const whole = Math.floor(frame / rate);
	const f = Math.max(0, Math.round(frame - whole * rate)) % Math.max(1, fps);
	const m = Math.floor(whole / 60);
	const s = whole % 60;
	return `${m}:${String(s).padStart(2, "0")}.${String(f).padStart(2, "0")}`;
}
/** The frame a typed time is: "5" (seconds), "1:05", "1:00:05", each with frames after a dot. None when it is no time. */
function frameOf(text, rate) {
	const m = /^\s*(?:(?:(\d+):)?(\d+):)?(\d+)(?:[.,](\d+))?\s*$/.exec(text);
	return m ? Math.ceil((Number(m[1] ?? 0) * 3600 + Number(m[2] ?? 0) * 60 + Number(m[3])) * rate - 1e-6) + Number(m[4] ?? 0) : null;
}
/** A plain colour as media: "color:#rrggbbaa". solid: how much of what is under it is hidden, 0 to 1. */
function colourOf(media) {
	const m = /^color:(#[0-9a-f]{6})([0-9a-f]{2})?$/.exec(media);
	return m ? {
		colour: m[1],
		solid: m[2] ? parseInt(m[2], 16) / 255 : 1
	} : null;
}
var colour = (c, solid) => `color:${c}${Math.round(solid * 255).toString(16).padStart(2, "0")}`;
function findClip(p, id) {
	for (const track of p.tracks) {
		const clip = track.clips.find((c) => c.id === id);
		if (clip) return {
			track,
			clip
		};
	}
	return null;
}
function findTransition(p, id) {
	for (const track of p.tracks) {
		const transition = track.transitions.find((t) => t.id === id);
		if (transition) return {
			track,
			transition
		};
	}
	return null;
}
/** The moment of the source a clip shows at one of its own frames (seconds). */
function sourceAt(c, offset, rate) {
	const step = num(c.speed) / rate;
	const span = c.length * step;
	const start = num(c.source_in);
	return c.reversed ? start + span - offset * step : start + offset * step;
}
function mediaName(media) {
	return (media.includes(":") ? media.slice(media.indexOf(":") + 1) : media).split("/").pop() || media;
}
/** A number as the exact fraction the editor keeps: 1.5 is "3/2", 0.333 is "333/1000". */
function fraction(x) {
	for (let d = 1; d <= 1e3; d++) {
		const n = Math.round(x * d);
		if (Math.abs(n / d - x) < 1e-9) return `${n}/${d}`;
	}
	return `${Math.round(x * 1e3)}/1000`;
}
// ../extensions/editor/web/src/state/store.ts
/** The page's one store: everything the views show is read from here, the same way by each. */
var INITIAL = {
	caps: null,
	doc: null,
	shown: null,
	sending: 0,
	selection: {
		clips: [],
		transition: null
	},
	playhead: 0,
	playing: false,
	copied: [],
	tool: "select",
	pickingSound: null,
	zoom: 60,
	ripple: true,
	snap: true,
	message: null,
	jobs: {}
};
var Store = class {
	state = INITIAL;
	listeners = /* @__PURE__ */ new Set();
	get = () => this.state;
	set = (change) => {
		const part = typeof change === "function" ? change(this.state) : change;
		this.state = {
			...this.state,
			...part
		};
		this.listeners.forEach((l) => l());
	};
	subscribe = (listener) => {
		this.listeners.add(listener);
		return () => this.listeners.delete(listener);
	};
};
function useStore(store, pick) {
	return (0, import__given_react.useSyncExternalStore)(store.subscribe, () => pick(store.get()));
}
// ../extensions/editor/web/src/state/context.ts
var EditorContext = (0, import__given_react.createContext)(null);
function useEditor() {
	const e = (0, import__given_react.useContext)(EditorContext);
	if (!e) throw new Error("useEditor outside <VideoEditor>");
	return e;
}
function useEditorState(pick) {
	return useStore(useEditor().store, pick);
}
// ../extensions/editor/web/src/state/selectors.ts
function rateOf(p) {
	if (!p) return 30;
	const [n, d] = p.rate.split("/");
	return Number(n) / Number(d ?? 1);
}
/** The selected clips that are still there, with their tracks. */
function selectedClips(s) {
	const p = s.shown;
	if (!p) return [];
	const want = new Set(s.selection.clips);
	return p.tracks.flatMap((track) => track.clips.filter((c) => want.has(c.id)).map((clip) => ({
		track,
		clip
	})));
}
/** The clip shown at a frame on a track. */
function clipOn(t, frame) {
	return t.clips.findLast((c) => c.start <= frame && frame < c.start + c.length);
}
/** The clip a split at the playhead would cut: not one that starts right there. */
function clipAt(t, frame) {
	const hits = t.clips.filter((c) => c.start < frame && frame < c.start + c.length);
	return hits[hits.length - 1];
}
/** What a clip goes by: its source's name, or for a plain colour the text on it. */
function clipName(c, host) {
	if (!colourOf(c.media)) return host.mediaName?.(c.media) ?? mediaName(c.media);
	return String(c.effects.find((x) => x.kind === "text")?.params.text ?? "").trim().split("\n")[0] || "Colour";
}
/** What makes a clip appear and go: its Fade, or on a title the text's own, which lets the video under it show. */
function fadeOf(c) {
	return colourOf(c.media) && c.effects.find((x) => x.kind === "text") || c.effects.find((x) => x.kind === "fade");
}
/** The tracks as they are listed: the video ones, the one drawn over the others first, then the sound. */
function asShown(p) {
	return [...p.tracks.filter((t) => t.kind === "video").reverse(), ...p.tracks.filter((t) => t.kind === "audio")];
}
/** The tracks of a kind with nothing on them between two frames, bottom first. */
function withRoom(p, kind, from, to) {
	return p.tracks.filter((t) => t.kind === kind && !t.clips.some((c) => c.start < to && c.start + c.length > from));
}
// ../extensions/editor/web/src/state/commands.ts
/** An id made in the page, so a batch can refer to what it creates (the server checks it is unique). */
function newId(prefix) {
	return `${prefix}_${crypto.getRandomValues(/* @__PURE__ */ new Uint32Array(2)).join("").slice(0, 12)}`;
}
function canSplit(e) {
	const s = e.store.get();
	return !!s.shown?.tracks.some((t) => clipAt(t, s.playhead));
}
/** Splits at the playhead: the selected clips under it, or every clip under it when none is selected. */
function split(e) {
	const s = e.store.get();
	if (!s.shown) return;
	const chosen = new Set(s.selection.clips);
	const under = s.shown.tracks.map((t) => clipAt(t, s.playhead)).filter((c) => c && (!chosen.size || chosen.has(c.id)));
	if (!under.length) return e.actions.say("There is no clip under the playhead to split.");
	e.actions.edit(under.map((c) => ({
		edit: "split",
		clip: c.id,
		at: s.playhead
	})), "Split");
}
/** The video clip whose frame Freeze would hold: a selected one under the playhead, else the topmost one there. */
function freezable(e) {
	const s = e.store.get();
	if (!s.shown) return null;
	const chosen = new Set(s.selection.clips);
	const under = s.shown.tracks.filter((t) => t.kind === "video").map((t) => clipOn(t, s.playhead)).filter((c) => c && c.facts.kind === "video" && num(c.speed) !== 0);
	return under.find((c) => chosen.has(c.id)) ?? under[under.length - 1] ?? null;
}
/** Holds the frame under the playhead for two seconds, then plays on. Later clips on that track move along. */
function freeze(e) {
	const c = freezable(e);
	if (!c) return e.actions.say("There is no video clip under the playhead to freeze.");
	const s = e.store.get();
	e.actions.edit([{
		edit: "freeze",
		clip: c.id,
		at: s.playhead,
		length: Math.round(2 * rateOf(s.shown)),
		id: newId("clip")
	}]);
}
function remove(e) {
	const s = e.store.get();
	const chosen = selectedClips(s).map((x) => x.clip.id);
	if (s.selection.transition) e.actions.edit([{
		edit: "remove_transition",
		transition: s.selection.transition
	}]);
	else if (chosen.length) e.actions.edit([{
		edit: "delete",
		clips: chosen,
		ripple: s.ripple
	}]);
	else return;
	e.store.set({ selection: {
		clips: [],
		transition: null
	} });
}
/** Two selected clips that touch on a track: blends the first into the second over half a second. */
function addTransition(e) {
	const pair = touchingPair(e);
	if (!pair) return e.actions.say("Select two clips that touch on a track to put a transition between them.");
	const s = e.store.get();
	const half = Math.max(1, Math.round(rateOf(s.shown) / 2));
	const length = Math.min(half, pair[0].length, pair[1].length);
	e.actions.edit([{
		edit: "add_transition",
		left: pair[0].id,
		right: pair[1].id,
		length,
		kind: s.caps?.transitions[0]?.name ?? "dissolve"
	}]);
}
function touchingPair(e) {
	const picked = selectedClips(e.store.get());
	if (picked.length !== 2 || picked[0].track.id !== picked[1].track.id) return null;
	const [a, b] = [picked[0].clip, picked[1].clip].sort((x, y) => x.start - y.start);
	return b.start === a.start + a.length && !picked[0].track.transitions.some((t) => t.left === a.id && t.right === b.id) ? [a, b] : null;
}
function join(e) {
	const pair = touchingPair(e);
	if (!pair) return;
	e.actions.edit([{
		edit: "join",
		left: pair[0].id,
		right: pair[1].id
	}]);
	e.store.set({ selection: {
		clips: [pair[0].id],
		transition: null
	} });
}
/** Adds media from the host's library at the playhead: pictures and videos on the first video track, sound on the
* first audio track; a track of the right kind is added when there is none. */
async function addMedia(e) {
	if (!e.host.pickMedia) return;
	const picked = await e.host.pickMedia("any", true);
	const s = e.store.get();
	if (!picked.length || !s.shown) return;
	const facts = await Promise.all(picked.map((m) => e.client.facts(m)));
	const edits = [];
	let at = s.playhead;
	const tracks = [...s.shown.tracks];
	for (const [i, media] of picked.entries()) {
		const kind = facts[i].kind === "audio" ? "audio" : "video";
		let track = tracks.find((t) => t.kind === kind);
		if (!track) {
			const id = newId("track");
			edits.push({
				edit: "add_track",
				kind,
				id
			});
			track = {
				id,
				kind,
				clips: [],
				transitions: [],
				muted: false,
				hidden: false
			};
			tracks.push(track);
		}
		const id = newId("clip");
		edits.push({
			edit: "insert",
			track: track.id,
			media,
			facts: facts[i],
			at,
			id
		});
		const length = facts[i].duration ? Math.floor(num(facts[i].duration) * rateOf(s.shown)) : 5 * Math.round(rateOf(s.shown));
		at += length;
	}
	e.actions.edit(edits, picked.length > 1 ? `Add ${picked.length} clips` : `Add ${e.host.mediaName?.(picked[0]) ?? mediaName(picked[0])}`);
}
function addTrack(e, kind) {
	e.actions.edit([{
		edit: "add_track",
		kind
	}]);
}
function step(e, frames) {
	const s = e.store.get();
	const end = Math.max(0, (s.doc?.duration ?? 1) - 1);
	e.store.set({
		playhead: Math.min(end, Math.max(0, s.playhead + frames)),
		playing: false
	});
}
function seek(e, frame) {
	const end = Math.max(0, (e.store.get().doc?.duration ?? 1) - 1);
	e.store.set({ playhead: Math.min(end, Math.max(0, Math.round(frame))) });
}
function playPause(e) {
	e.store.set((s) => ({ playing: !s.playing && (s.doc?.duration ?? 0) > 0 }));
}
function zoom(e, factor) {
	e.store.set((s) => ({ zoom: Math.min(1200, Math.max(2, s.zoom * factor)) }));
}
/** The selected clips kept to paste, as they are now: they can be deleted meanwhile. */
function copy(e) {
	const picked = selectedClips(e.store.get());
	if (picked.length) e.store.set({ copied: picked.map(({ track, clip }) => ({
		track: track.id,
		kind: track.kind,
		clip
	})) });
}
function cut(e) {
	if (!selectedClips(e.store.get()).length) return;
	copy(e);
	remove(e);
}
/** What was copied, put at a frame: on the tracks it came from, or the first of their kind when those are gone. */
function paste(e, at = e.store.get().playhead) {
	const s = e.store.get();
	if (!s.shown || !s.copied.length) return;
	const edits = [];
	const made = /* @__PURE__ */ new Map();
	const trackFor = (kind, wanted) => {
		const there = s.shown.tracks.find((t) => t.id === wanted) ?? s.shown.tracks.find((t) => t.kind === kind);
		if (there) return there.id;
		if (!made.has(kind)) {
			made.set(kind, newId("track"));
			edits.push({
				edit: "add_track",
				kind,
				id: made.get(kind)
			});
		}
		return made.get(kind);
	};
	const clips = s.copied.map((x) => ({
		track: trackFor(x.kind, x.track),
		clip: {
			...x.clip,
			id: newId("clip")
		}
	}));
	edits.push({
		edit: "paste",
		clips,
		at
	});
	e.actions.edit(edits, "Paste");
	e.store.set({ selection: {
		clips: clips.map((x) => x.clip.id),
		transition: null
	} });
}
/** The selected clips again, right after them. What was copied before stays copied. */
function duplicate(e) {
	const { copied } = e.store.get();
	const picked = selectedClips(e.store.get());
	if (!picked.length) return;
	copy(e);
	paste(e, Math.max(...picked.map((x) => x.clip.start + x.clip.length)));
	e.store.set({ copied });
}
/** A clip's own sound off, or on again. */
function silence(e, clip, silent) {
	e.actions.edit([{
		edit: "silence",
		clip,
		silent
	}], silent ? "Mute" : "Turn the sound on");
}
function separateSound(e, clip) {
	const id = newId("clip");
	e.actions.edit([{
		edit: "separate_sound",
		clip,
		id
	}]);
	e.store.set({ selection: {
		clips: [id],
		transition: null
	} });
}
/** To the nearest cut before the playhead, or after it. */
function toCut(e, way) {
	const s = e.store.get();
	const cuts = [...new Set(s.shown?.tracks.flatMap((t) => t.clips.flatMap((c) => [c.start, c.start + c.length])) ?? [])].sort((a, b) => a - b);
	const to = way > 0 ? cuts.find((x) => x > s.playhead) : cuts.findLast((x) => x < s.playhead);
	e.store.set({ playing: false });
	if (to != null) seek(e, to);
}
/** One of the sounds the editor keeps, chosen by the person; none when they close the list. */
function pickSound(e) {
	return new Promise((done) => e.store.set({
		pickingSound: done,
		playing: false
	}));
}
/** Music from the playhead on, over the video that is there: on an audio track with room, or a new one, and no longer than
* the video. */
async function addSound(e) {
	const media = await pickSound(e);
	const p = e.store.get().shown;
	if (!media || !p) return;
	let facts;
	try {
		facts = await e.client.facts(media);
	} catch (err) {
		return e.actions.say(err instanceof Error ? err.message : String(err), "error");
	}
	const { doc, playhead } = e.store.get();
	const whole = Math.max(1, Math.floor(num(facts.duration) * rateOf(p)));
	const left = (doc?.duration ?? 0) - playhead;
	const at = left > 1 ? playhead : doc?.duration ?? 0;
	const length = left > 1 ? Math.min(whole, left) : whole;
	const edits = [];
	let track = withRoom(p, "audio", at, at + length)[0]?.id;
	if (!track) edits.push({
		edit: "add_track",
		kind: "audio",
		id: track = newId("track")
	});
	const id = newId("clip");
	edits.push({
		edit: "insert",
		track,
		media,
		facts,
		at,
		length,
		id
	});
	e.actions.edit(edits, `Add ${mediaName(media)}`);
	e.store.set({ selection: {
		clips: [id],
		transition: null
	} });
}
/** Text over the video from the playhead on, for four seconds: on a track above all there is then, or a new one. */
function addTitle(e) {
	const { shown: p, playhead: at } = e.store.get();
	if (!p) return;
	const length = Math.round(4 * rateOf(p));
	const busy = p.tracks.findLastIndex((t) => t.kind === "video" && t.clips.some((c) => c.start < at + length && c.start + c.length > at));
	const edits = [];
	let track = withRoom(p, "video", at, at + length).find((t) => p.tracks.indexOf(t) > busy)?.id;
	if (!track) edits.push({
		edit: "add_track",
		kind: "video",
		id: track = newId("track")
	});
	const id = newId("clip");
	edits.push({
		edit: "insert",
		track,
		media: colour("#000000", 0),
		facts: {
			kind: "image",
			duration: null,
			rate: null,
			width: 0,
			height: 0,
			has_audio: false
		},
		at,
		length,
		id
	}, {
		edit: "add_effect",
		clip: id,
		kind: "text",
		params: {
			text: "Title",
			place: "Middle",
			size: 12
		}
	});
	e.actions.edit(edits, "Add a title");
	e.store.set({
		selection: {
			clips: [id],
			transition: null
		},
		playing: false
	});
}
/** How long a clip takes to appear, or to go, in seconds. 0 at both ends: it does not fade. */
function setFade(e, clip, side, seconds) {
	const p = e.store.get().shown;
	const c = p && findClip(p, clip)?.clip;
	const fade = c && fadeOf(c);
	const other = side === "fade_in" ? "fade_out" : "fade_in";
	if (!fade) e.actions.edit([{
		edit: "add_effect",
		clip,
		kind: "fade",
		params: { [side]: seconds }
	}], "Fade");
	else if (fade.kind === "fade" && !seconds && !Number(fade.params[other] ?? 0)) e.actions.edit([{
		edit: "remove_effect",
		clip,
		effect: fade.id
	}], "Fade");
	else e.actions.edit([{
		edit: "set_effect",
		clip,
		effect: fade.id,
		params: { [side]: seconds }
	}], "Fade");
}
function toggleCut(e) {
	e.store.set((s) => ({ tool: s.tool === "cut" ? "select" : "cut" }));
}
/** A track in the place of the one listed over it (-1) or under it (1), among those of its kind. */
function moveTrack(e, track, way) {
	const p = e.store.get().shown;
	if (!p) return;
	const order = asShown(p);
	const at = order.findIndex((t) => t.id === track);
	const other = order[at + way];
	if (at >= 0 && other?.kind === order[at].kind) e.actions.edit([{
		edit: "move_track",
		track,
		to: p.tracks.findIndex((t) => t.id === other.id)
	}]);
}
// ../extensions/editor/web/src/ui/icons.tsx
var import_jsx_runtime = require_jsx_runtime();
/** The editor's icons: plain strokes on a 24-unit grid, in the text colour. */
var PATHS = {
	play: "M7 5l12 7-12 7z",
	pause: "M7 5h3v14H7zM14 5h3v14h-3z",
	first: "M6 5v14M18 5L9 12l9 7z",
	last: "M18 5v14M6 5l9 7-9 7z",
	back: "M15 6l-6 6 6 6",
	forward: "M9 6l6 6-6 6",
	undo: "M9 14L4 9l5-5M4 9h11a5 5 0 010 10h-4",
	redo: "M15 14l5-5-5-5M20 9H9a5 5 0 000 10h4",
	split: "M12 3v18M5 8l4 4-4 4M19 8l-4 4 4 4",
	trash: "M5 7h14M10 11v6M14 11v6M7 7l1 13h8l1-13M9 7V4h6v3",
	plus: "M12 5v14M5 12h14",
	zoomIn: "M10 4a6 6 0 100 12 6 6 0 000-12zM20 20l-5.5-5.5M10 7v6M7 10h6",
	zoomOut: "M10 4a6 6 0 100 12 6 6 0 000-12zM20 20l-5.5-5.5M7 10h6",
	fit: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
	export: "M12 15V3M7 8l5-5 5 5M5 14v6h14v-6",
	eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 100 6 3 3 0 000-6z",
	eyeOff: "M3 3l18 18M10.6 6.1A9 9 0 0112 6c6 0 10 6 10 6a15 15 0 01-3 3.6M6.6 6.6C3.6 8.4 2 12 2 12s4 6 10 6a9 9 0 004-1",
	sound: "M4 9h4l5-4v14l-5-4H4zM17 9a4 4 0 010 6",
	mute: "M4 9h4l5-4v14l-5-4H4zM17 9l4 6M21 9l-4 6",
	close: "M6 6l12 12M18 6L6 18",
	list: "M4 6h16M4 12h16M4 18h16",
	magnet: "M6 4v8a6 6 0 0012 0V4M6 8h4M14 8h4",
	ripple: "M3 12h4l2-4 2 8 2-4h8",
	join: "M4 12h16M8 8l-4 4 4 4M16 8l4 4-4 4",
	transition: "M4 18L20 6M4 6h7M13 18h7",
	freeze: "M12 2v20M3.3 7l17.4 10M3.3 17l17.4-10M9 4l3 2 3-2M9 20l3-2 3 2",
	camera: "M4 8h3l2-3h6l2 3h3v11H4zM12 10a3.5 3.5 0 100 7 3.5 3.5 0 000-7z",
	more: "M5 12h.01M12 12h.01M19 12h.01",
	copy: "M9 9h11v11H9zM5 15H4V4h11v1",
	paste: "M9 4h6v3H9zM9 5H6v15h12V5h-3M9 12h6M9 16h4",
	prevCut: "M5 5v14M19 6l-6 6 6 6",
	nextCut: "M19 5v14M5 6l6 6-6 6",
	scissors: "M6 7a2 2 0 100-.1M6 17a2 2 0 100-.1M8 8l12 9M8 16l12-9"
};
function Icon({ name, size = 18 }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("svg", {
		width: size,
		height: size,
		viewBox: "0 0 24 24",
		fill: "none",
		stroke: "currentColor",
		strokeWidth: 1.8,
		strokeLinecap: "round",
		strokeLinejoin: "round",
		"aria-hidden": "true",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("path", {
			d: PATHS[name],
			fill: name === "play" || name === "first" || name === "last" ? "currentColor" : "none"
		})
	});
}
// ../extensions/editor/web/src/ui/Button.tsx
/**
* A button. `tip` names it in a few words (shown on hover and read by screen readers). While `busy` it shows that it
* is working and cannot be pressed again; it stays so until its action has finished.
*/
function Button({ icon, children, tip, onClick, disabled, busy, tone = "plain", active, label }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
		type: "button",
		className: `reel-btn reel-btn-${tone}${active ? " reel-on" : ""}${busy ? " reel-busy" : ""}`,
		onClick,
		disabled: disabled || busy,
		"aria-label": label ?? tip,
		"aria-pressed": active,
		"data-tip": tip,
		"aria-busy": busy,
		children: [icon && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Icon, { name: icon }), children && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children })]
	});
}
// ../extensions/editor/web/src/ui/ColorField.tsx
/** A colour (#rrggbb) from the browser's picker. The field follows the picker as it moves; the colour is taken when
* the picker closes, so one choice is one change. */
function ColorField({ label, tip, value, onChange }) {
	const [shown, setShown] = (0, import__given_react.useState)(value);
	const ref = (0, import__given_react.useRef)(null);
	(0, import__given_react.useEffect)(() => setShown(value), [value]);
	(0, import__given_react.useEffect)(() => {
		const input = ref.current;
		if (!input) return;
		const taken = () => {
			if (input.value !== value) onChange(input.value);
		};
		input.addEventListener("change", taken);
		return () => input.removeEventListener("change", taken);
	}, [value, onChange]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
		className: "reel-field",
		"data-tip": tip,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
			ref,
			type: "color",
			className: "reel-color",
			value: shown,
			onChange: (e) => setShown(e.target.value)
		})]
	});
}
// ../extensions/editor/web/src/ui/NumberField.tsx
/**
* A number typed in. It behaves as any field on the web; the value is taken when the person presses Enter or leaves
* the field, and one out of range is brought back into it.
*/
function NumberField({ label, tip, value, onChange, min, max, step, suffix, width = 72 }) {
	const [text, setText] = (0, import__given_react.useState)(String(value));
	(0, import__given_react.useEffect)(() => setText(String(value)), [value]);
	const commit = () => {
		const n = Number(text.replace(",", "."));
		if (!Number.isFinite(n) || text.trim() === "") return setText(String(value));
		const v = Math.min(max ?? 1e400, Math.max(min ?? -1e400, n));
		setText(String(v));
		if (v !== value) onChange(v);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
		className: "reel-field",
		"data-tip": tip,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
			className: "reel-input",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
				inputMode: "decimal",
				value: text,
				style: { width },
				step,
				onChange: (e) => setText(e.target.value),
				onBlur: commit,
				onKeyDown: (e) => {
					if (e.key === "Enter") commit();
					if (e.key === "Escape") setText(String(value));
				}
			}), suffix && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("em", { children: suffix })]
		})]
	});
}
// ../extensions/editor/web/src/ui/Select.tsx
/** One choice among a few. */
function Select({ label, tip, value, options, onChange }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
		className: "reel-field",
		"data-tip": tip,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("select", {
			value,
			onChange: (e) => onChange(e.target.value),
			children: options.map((o) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", {
				value: o.value,
				children: o.label
			}, o.value))
		})]
	});
}
// ../extensions/editor/web/src/ui/Slider.tsx
/** A setting with a range: a slider and the exact number beside it. The value is sent when the slider is let go. */
function Slider({ label, tip, value, min, max, step, onChange }) {
	const [v, setV] = (0, import__given_react.useState)(value);
	(0, import__given_react.useEffect)(() => setV(value), [value]);
	const send = () => {
		if (v !== value) onChange(v);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
		className: "reel-slider",
		"data-tip": tip,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
				type: "range",
				min,
				max,
				step,
				value: v,
				onChange: (e) => setV(Number(e.target.value)),
				onPointerUp: send,
				onKeyUp: send,
				onBlur: send
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("output", { children: Number(v.toFixed(3)) })
		]
	});
}
// ../extensions/editor/web/src/ui/Toggle.tsx
/** An on-off switch with its label; `tip` says what it does and what to weigh. */
function Toggle({ label, tip, value, onChange, disabled }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
		className: "reel-toggle",
		"data-tip": tip,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
				type: "checkbox",
				role: "switch",
				checked: value,
				disabled,
				onChange: (e) => onChange(e.target.checked)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: "reel-track",
				"aria-hidden": "true"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label })
		]
	});
}
// ../extensions/editor/web/src/ui/TextArea.tsx
/** Lines of text typed in, taken when the field is left. Enter starts a new line; Escape puts back what was there. */
function TextArea({ label, tip, value, onChange }) {
	const [text, setText] = (0, import__given_react.useState)(value);
	(0, import__given_react.useEffect)(() => setText(value), [value]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
		className: "reel-field reel-field-tall",
		"data-tip": tip,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("textarea", {
			className: "reel-text",
			rows: Math.min(6, Math.max(2, text.split("\n").length)),
			value: text,
			onChange: (e) => setText(e.target.value),
			onBlur: () => {
				if (text !== value) onChange(text);
			},
			onKeyDown: (e) => {
				if (e.key === "Escape") setText(value);
			}
		})]
	});
}
// ../extensions/editor/web/src/inspector/EffectForm.tsx
/** One effect on a clip: each of its settings, drawn from the kind's own description, with its tip. */
function EffectForm({ clip, effect, kind, index, first, last }) {
	const e = useEditor();
	if (!kind) return null;
	const set = (name, value) => e.actions.edit([{
		edit: "set_effect",
		clip,
		effect: effect.id,
		params: { [name]: value }
	}], `Change ${kind.label}`);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", {
		className: "reel-effect",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("legend", {
				"data-tip": kind.tip,
				children: kind.label
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "reel-effect-tools",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "back",
						tip: "Apply earlier",
						disabled: first,
						label: `Move ${kind.label} up`,
						onClick: () => e.actions.edit([{
							edit: "move_effect",
							clip,
							effect: effect.id,
							to: index - 1
						}])
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "forward",
						tip: "Apply later",
						disabled: last,
						label: `Move ${kind.label} down`,
						onClick: () => e.actions.edit([{
							edit: "move_effect",
							clip,
							effect: effect.id,
							to: index + 1
						}])
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "trash",
						tip: `Remove ${kind.label}`,
						onClick: () => e.actions.edit([{
							edit: "remove_effect",
							clip,
							effect: effect.id
						}])
					})
				]
			}),
			kind.params.map((p) => {
				if (p.when && !(effect.params[p.when] ?? kind.params.find((q) => q.name === p.when)?.default)) return null;
				const v = effect.params[p.name] ?? p.default;
				if (p.type === "number") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Slider, {
					label: p.label,
					tip: p.tip,
					value: Number(v),
					min: p.min ?? 0,
					max: p.max ?? 1,
					step: p.step ?? .01,
					onChange: (x) => set(p.name, x)
				}, p.name);
				if (p.type === "text") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TextArea, {
					label: p.label,
					tip: p.tip,
					value: String(v),
					onChange: (x) => set(p.name, x)
				}, p.name);
				if (p.type === "color") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ColorField, {
					label: p.label,
					tip: p.tip,
					value: String(v),
					onChange: (x) => set(p.name, x)
				}, p.name);
				if (p.type === "bool") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Toggle, {
					label: p.label,
					tip: p.tip,
					value: !!v,
					onChange: (x) => set(p.name, x)
				}, p.name);
				if (p.type === "choice") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Select, {
					label: p.label,
					tip: p.tip,
					value: String(v),
					options: p.choices.map((c) => ({
						value: c,
						label: c
					})),
					onChange: (x) => set(p.name, x)
				}, p.name);
				return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "reel-field",
					"data-tip": p.tip,
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: p.label }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						tip: `Choose the ${p.label.toLowerCase()}`,
						onClick: async () => {
							const [media] = await e.host.pickMedia?.(p.accepts || "any", false) ?? [];
							if (media) set(p.name, media);
						},
						children: v ? e.host.mediaName?.(String(v)) ?? String(v).split("/").pop() : "Choose…"
					})]
				}, p.name);
			})
		]
	});
}
// ../extensions/editor/web/src/inspector/ClipPanel.tsx
var SPEEDS = [
	.25,
	.5,
	1,
	1.5,
	2,
	4
];
function ClipPanel({ id }) {
	const e = useEditor();
	const clip = useEditorState((s) => s.shown ? findClip(s.shown, id)?.clip ?? null : null);
	const track = useEditorState((s) => s.shown ? findClip(s.shown, id)?.track ?? null : null);
	const caps = useEditorState((s) => s.caps);
	const rate = useEditorState((s) => rateOf(s.shown));
	const jobs = useEditorState((s) => s.jobs);
	const [sensitivity, setSensitivity] = (0, import__given_react.useState)(.5);
	const [shotsJob, setShotsJob] = (0, import__given_react.useState)(null);
	const shots = shotsJob ? jobs[shotsJob] : void 0;
	(0, import__given_react.useEffect)(() => {
		if (!shots || shots.state === "waiting" || shots.state === "running") return;
		setShotsJob(null);
		if (shots.state !== "done") return e.actions.say(shots.error ?? "Shots could not be found.", "error");
		const at = shots.result ?? [];
		if (!at.length) return e.actions.say("No change of shot was found in the clip.");
		e.actions.edit([{
			edit: "split_many",
			clip: id,
			at
		}]);
		e.actions.say(`The clip was split at ${at.length} change${at.length === 1 ? "" : "s"} of shot.`);
	}, [
		shots,
		e,
		id
	]);
	if (!clip || !track) return null;
	const speed = num(clip.speed);
	const name = clipName(clip, e.host);
	const plain = colourOf(clip.media);
	const paint = (c, solid) => e.actions.edit([{
		edit: "replace",
		clip: clip.id,
		media: colour(c, solid),
		facts: clip.facts
	}], "Background");
	const fits = (applies) => applies === "any" || (applies === "video" ? track.kind === "video" && clip.facts.kind !== "audio" : clip.facts.has_audio);
	const picks = e.host.picks ?? [
		"video",
		"audio",
		"picture"
	];
	const suppliable = (k) => k.params.every((p) => p.type !== "media" || !!e.host.pickMedia && picks.includes(p.accepts || "video"));
	const kinds = (caps?.effects ?? []).filter((k) => fits(k.applies_to) && suppliable(k));
	const from = num(clip.source_in);
	const span = clip.length * speed / rate;
	const replace = async () => {
		const media = track.kind === "audio" ? await pickSound(e) : (await e.host.pickMedia?.("any", false))?.[0];
		if (media) e.actions.edit([{
			edit: "replace",
			clip: clip.id,
			media
		}]);
	};
	const findShots = async () => {
		try {
			const job = await e.client.findShots(e.store.get().doc.project.id, clip.id, sensitivity);
			e.actions.track(job);
			setShotsJob(job.id);
		} catch (err) {
			e.actions.say(err instanceof Error ? err.message : String(err), "error");
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "reel-panel",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
				title: plain ? void 0 : clip.media,
				children: name
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "reel-dim",
				children: [
					timecode(clip.length, rate),
					" on the timeline",
					!plain && " · ",
					plain ? null : speed === 0 ? `held frame at ${timecode(Math.round(from * rate), rate)}` : `source ${timecode(Math.round(from * rate), rate)} to ${timecode(Math.round((from + span) * rate), rate)}`
				]
			}),
			plain && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Toggle, {
				label: "Background",
				tip: "Fills the picture with a colour behind the text. Off: the video under it is seen.",
				value: plain.solid > 0,
				onChange: (v) => paint(plain.colour, v ? 1 : 0)
			}), plain.solid > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ColorField, {
				label: "Colour",
				tip: "The colour of the background.",
				value: plain.colour,
				onChange: (c) => paint(c, plain.solid)
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Slider, {
				label: "Opacity",
				tip: "Percent. Lower lets the video under it show through.",
				value: Math.round(plain.solid * 100),
				min: 1,
				max: 100,
				step: 1,
				onChange: (v) => paint(plain.colour, v / 100)
			})] })] }),
			speed !== 0 && !plain && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "reel-speeds",
				role: "group",
				"aria-label": "Speed",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(NumberField, {
					label: "Speed",
					tip: "How fast the clip plays. 2 is twice as fast and half as long; 0.5 is slow motion.",
					value: Number(speed.toFixed(3)),
					min: .05,
					max: 20,
					step: .05,
					suffix: "×",
					onChange: (v) => e.actions.edit([{
						edit: "speed",
						clip: clip.id,
						speed: fraction(v),
						ripple: e.store.get().ripple
					}])
				}), SPEEDS.map((v) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					tip: `${v}× speed`,
					active: Math.abs(speed - v) < 1e-9,
					onClick: () => e.actions.edit([{
						edit: "speed",
						clip: clip.id,
						speed: fraction(v),
						ripple: e.store.get().ripple
					}]),
					children: `${v}×`
				}, v))]
			}), clip.facts.kind !== "image" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Toggle, {
				label: "Reverse",
				tip: "Plays the clip backwards. It shows the same part of its source for as long.",
				value: clip.reversed,
				onChange: () => e.actions.edit([{
					edit: "reverse",
					clip: clip.id
				}])
			})] }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "reel-row-buttons",
				children: !plain && (e.host.pickMedia || track.kind === "audio") && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					tip: "Show other media in this clip's place",
					onClick: () => void replace(),
					children: "Replace…"
				})
			}),
			clip.facts.kind === "video" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "reel-group",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Slider, {
					label: "Shot sensitivity",
					tip: "Higher finds subtler changes of shot; lower finds only clear cuts.",
					value: sensitivity,
					min: 0,
					max: 1,
					step: .05,
					onChange: setSensitivity
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "scissors",
					tip: "Split the clip at every change of shot",
					busy: !!shotsJob,
					onClick: () => void findShots(),
					children: shots ? `Finding shots ${Math.round(shots.progress * 100)}%` : "Split at shots"
				})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h4", { children: "Effects" }),
			clip.effects.map((fx, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(EffectForm, {
				clip: clip.id,
				effect: fx,
				kind: caps?.effects.find((k) => k.name === fx.kind),
				first: i === 0,
				last: i === clip.effects.length - 1,
				index: i
			}, fx.id)),
			kinds.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Select, {
				label: "Add effect",
				value: "",
				options: [{
					value: "",
					label: "Choose…"
				}, ...kinds.map((k) => ({
					value: k.name,
					label: k.label
				}))],
				onChange: (kind) => kind && e.actions.edit([{
					edit: "add_effect",
					clip: clip.id,
					kind,
					params: {}
				}])
			})
		]
	});
}
// ../extensions/editor/web/src/inspector/ProjectPanel.tsx
var RATES = [
	"24000/1001",
	"24/1",
	"25/1",
	"30000/1001",
	"30/1",
	"50/1",
	"60000/1001",
	"60/1"
];
function rateLabel(r) {
	const [n, d] = r.split("/");
	return `${Number((Number(n) / Number(d)).toFixed(3))} fps`;
}
function ProjectPanel() {
	const e = useEditor();
	const p = useEditorState((s) => s.shown);
	const rates = RATES.includes(p.rate) ? RATES : [p.rate, ...RATES];
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "reel-panel",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: "Project" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(NumberField, {
				label: "Width",
				tip: "The picture's width in pixels. Sources of another shape are fitted inside it.",
				value: p.width,
				min: 16,
				max: 7680,
				step: 2,
				suffix: "px",
				onChange: (width) => e.actions.edit([{
					edit: "set_format",
					width: Math.round(width / 2) * 2
				}])
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(NumberField, {
				label: "Height",
				tip: "The picture's height in pixels.",
				value: p.height,
				min: 16,
				max: 4320,
				step: 2,
				suffix: "px",
				onChange: (height) => e.actions.edit([{
					edit: "set_format",
					height: Math.round(height / 2) * 2
				}])
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Select, {
				label: "Frame rate",
				tip: "Frames per second of the timeline and the export. A change keeps every clip's time.",
				value: p.rate,
				options: rates.map((r) => ({
					value: r,
					label: rateLabel(r)
				})),
				onChange: (rate) => e.actions.edit([{
					edit: "set_format",
					rate
				}])
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "reel-dim",
				children: "Select a clip to change its speed, colour or sound."
			})
		]
	});
}
// ../extensions/editor/web/src/inspector/TransitionPanel.tsx
function TransitionPanel({ id }) {
	const e = useEditor();
	const t = useEditorState((s) => s.shown ? findTransition(s.shown, id)?.transition ?? null : null);
	const kinds = useEditorState((s) => s.caps?.transitions ?? []);
	const rate = useEditorState((s) => rateOf(s.shown));
	if (!t) return null;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "reel-panel",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: "Transition" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Select, {
				label: "Kind",
				tip: kinds.find((k) => k.name === t.kind)?.tip,
				value: t.kind,
				options: kinds.map((k) => ({
					value: k.name,
					label: k.label
				})),
				onChange: (kind) => e.actions.edit([{
					edit: "set_transition",
					transition: t.id,
					kind
				}])
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(NumberField, {
				label: "Length",
				tip: "How long the two clips overlap. A longer one pulls the clips after it back.",
				value: Number((t.length / rate).toFixed(2)),
				min: 1 / rate,
				max: 60,
				step: .1,
				suffix: "s",
				onChange: (sec) => e.actions.edit([{
					edit: "set_transition",
					transition: t.id,
					length: Math.max(1, Math.round(sec * rate))
				}])
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "trash",
				tone: "danger",
				tip: "Remove the transition",
				onClick: () => {
					e.actions.edit([{
						edit: "remove_transition",
						transition: t.id
					}]);
					e.store.set({ selection: {
						clips: [],
						transition: null
					} });
				},
				children: "Remove"
			})
		]
	});
}
// ../extensions/editor/web/src/inspector/Inspector.tsx
/** The settings of what is selected: a clip, a transition, or (nothing selected) the project. */
function Inspector() {
	const shown = useEditorState((s) => s.shown);
	const transition = useEditorState((s) => s.selection.transition && s.shown ? findTransition(s.shown, s.selection.transition)?.transition.id ?? null : null);
	const count = useEditorState((s) => selectedClips(s).length);
	const one = useEditorState((s) => selectedClips(s).length === 1 ? s.selection.clips.find((id) => s.shown?.tracks.some((t) => t.clips.some((c) => c.id === id))) : null);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("aside", {
		className: "reel-inspector",
		"aria-label": "Settings",
		children: !shown ? null : transition ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TransitionPanel, { id: transition }) : one ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ClipPanel, { id: one }) : count > 1 ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
			className: "reel-dim",
			children: [count, " clips selected."]
		}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ProjectPanel, {})
	});
}
// ../extensions/editor/web/src/ProjectList.tsx
/** The projects, newest change first: open one, start one from media, or delete one. */
function ProjectList({ onProject }) {
	const e = useEditor();
	const [list, setList] = (0, import__given_react.useState)(null);
	const [error, setError] = (0, import__given_react.useState)(null);
	const [creating, setCreating] = (0, import__given_react.useState)(false);
	const load = (0, import__given_react.useCallback)(() => e.client.projects().then(setList, (err) => setError(String(err.message ?? err))), [e]);
	(0, import__given_react.useEffect)(() => {
		load();
	}, [load]);
	const create = async () => {
		const sources = e.host.pickMedia ? await e.host.pickMedia("any", true) : [];
		if (e.host.pickMedia && !sources.length) return;
		setCreating(true);
		try {
			onProject((await e.client.create({
				name: "Untitled",
				sources
			})).project.id);
		} catch (err) {
			setError(err instanceof Error ? err.message : String(err));
		} finally {
			setCreating(false);
		}
	};
	const remove = async (p) => {
		setList((l) => l?.filter((x) => x.id !== p.id) ?? null);
		await e.client.remove(p.id).catch((err) => {
			setError(err.message);
			load();
		});
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "reel-projects",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "reel-projects-head",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "Video projects" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "plus",
					tone: "primary",
					tip: "A new project from media",
					busy: creating,
					onClick: () => void create(),
					children: "New project"
				})]
			}),
			error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "reel-error",
				children: error
			}),
			list === null && !error && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "reel-dim",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "reel-spinner" }), " Loading projects…"]
			}),
			list?.length === 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "reel-dim",
				children: "No projects yet. A new project starts from the videos you choose."
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", { children: list?.map((p) => {
				const [n, d] = p.rate.split("/");
				return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
					className: "reel-project",
					onClick: () => onProject(p.id),
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", { children: p.name }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "reel-dim",
						children: timecode(p.duration, Number(n) / Number(d ?? 1))
					})]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "trash",
					tip: `Delete ${p.name}`,
					onClick: () => void remove(p)
				})] }, p.id);
			}) })
		]
	});
}
// ../extensions/editor/web/src/state/predict.ts
function onTrack(p, trackId, f) {
	return {
		...p,
		tracks: p.tracks.map((t) => t.id === trackId ? f(t) : t)
	};
}
function trackOf(p, clipId) {
	return p.tracks.find((t) => t.clips.some((c) => c.id === clipId));
}
function sorted(clips) {
	return [...clips].sort((a, b) => a.start - b.start);
}
var PREDICT = {
	move: (e) => (p) => {
		const from = trackOf(p, e.clip);
		const clip = from?.clips.find((c) => c.id === e.clip);
		if (!from || !clip) return p;
		const to = e.track ?? from.id;
		const moved = {
			...clip,
			start: e.start
		};
		return onTrack(onTrack(p, from.id, (t) => ({
			...t,
			clips: t.clips.filter((c) => c.id !== clip.id),
			transitions: t.transitions.filter((x) => x.left !== clip.id && x.right !== clip.id)
		})), to, (t) => ({
			...t,
			clips: sorted([...t.clips, moved])
		}));
	},
	trim: (e) => (p) => {
		const t = trackOf(p, e.clip);
		const c = t?.clips.find((x) => x.id === e.clip);
		if (!t || !c) return p;
		const to = e.to;
		const changed = e.edge === "end" ? {
			...c,
			length: to - c.start
		} : e.ripple ? {
			...c,
			length: c.length - (to - c.start)
		} : {
			...c,
			start: to,
			length: c.length - (to - c.start)
		};
		const shift = e.ripple ? changed.start + changed.length - (c.start + c.length) : 0;
		return onTrack(p, t.id, (tr) => ({
			...tr,
			clips: tr.clips.map((x) => x.id === c.id ? changed : x.start >= c.start + c.length ? {
				...x,
				start: x.start + shift
			} : x)
		}));
	},
	split: (e) => (p) => {
		const t = trackOf(p, e.clip);
		const c = t?.clips.find((x) => x.id === e.clip);
		const at = e.at;
		if (!t || !c || at <= c.start || at >= c.start + c.length) return p;
		const right = {
			...c,
			id: e.id ?? `${c.id}~`,
			start: at,
			length: c.start + c.length - at
		};
		return onTrack(p, t.id, (tr) => ({
			...tr,
			clips: sorted([...tr.clips.map((x) => x.id === c.id ? {
				...c,
				length: at - c.start
			} : x), right])
		}));
	},
	freeze: (e) => (p) => {
		const t = trackOf(p, e.clip);
		const c = t?.clips.find((x) => x.id === e.clip);
		const at = e.at;
		const n = e.length;
		if (!t || !c || !n || at < c.start || at >= c.start + c.length) return p;
		const end = c.start + c.length;
		const hold = {
			...c,
			id: e.id ?? `${c.id}~held`,
			start: at,
			length: n,
			speed: "0",
			reversed: false
		};
		const rest = {
			...c,
			id: at > c.start ? `${c.id}~` : c.id,
			start: at + n,
			length: end - at
		};
		return onTrack(p, t.id, (tr) => ({
			...tr,
			clips: sorted([
				...tr.clips.flatMap((x) => x.id !== c.id ? [x.start >= end ? {
					...x,
					start: x.start + n
				} : x] : at > c.start ? [{
					...c,
					length: at - c.start
				}] : []),
				hold,
				rest
			])
		}));
	},
	shift: (e) => (p) => {
		const moved = new Set(e.clips);
		return {
			...p,
			tracks: p.tracks.map((t) => ({
				...t,
				clips: sorted(t.clips.map((c) => moved.has(c.id) ? {
					...c,
					start: c.start + e.by
				} : c))
			}))
		};
	},
	replace: (e) => (p) => ({
		...p,
		tracks: p.tracks.map((t) => ({
			...t,
			clips: t.clips.map((c) => c.id === e.clip ? {
				...c,
				media: e.media,
				...e.facts ? { facts: e.facts } : {}
			} : c)
		}))
	}),
	move_track: (e) => (p) => {
		const t = p.tracks.find((x) => x.id === e.track);
		const rest = p.tracks.filter((x) => x.id !== e.track);
		return t ? {
			...p,
			tracks: [
				...rest.slice(0, e.to),
				t,
				...rest.slice(e.to)
			]
		} : p;
	},
	silence: (e) => (p) => ({
		...p,
		tracks: p.tracks.map((t) => ({
			...t,
			clips: t.clips.map((c) => c.id === e.clip ? {
				...c,
				silent: e.silent
			} : c)
		}))
	}),
	delete: (e) => (p) => {
		const gone = new Set(e.clips);
		return {
			...p,
			tracks: p.tracks.map((t) => {
				let clips = t.clips.filter((c) => !gone.has(c.id));
				if (e.ripple) for (const c of [...t.clips].filter((x) => gone.has(x.id)).sort((a, b) => b.start - a.start)) clips = clips.map((x) => x.start >= c.start + c.length ? {
					...x,
					start: x.start - c.length
				} : x);
				return {
					...t,
					clips,
					transitions: t.transitions.filter((x) => !gone.has(x.left) && !gone.has(x.right))
				};
			})
		};
	}
};
/** The project as it will look after these edits, as far as the page can tell. */
function predict(p, edits) {
	return edits.reduce((acc, e) => PREDICT[e.edit]?.(e)?.(acc) ?? acc, p);
}
// ../extensions/editor/web/src/state/actions.ts
/**
* Everything the page does to a project goes through here. Edits are sent one at a time, in order, each with the
* revision it was made on; meanwhile the page shows them predicted (predict.ts). The server's answer replaces the
* prediction; a refused edit is taken back with the server's reason.
*/
var Actions = class {
	store;
	client;
	queue = [];
	running = false;
	constructor(store, client) {
		this.store = store;
		this.client = client;
	}
	async open(projectId) {
		this.queue = [];
		this.store.set({
			doc: null,
			shown: null,
			selection: {
				clips: [],
				transition: null
			},
			playhead: 0,
			playing: false,
			message: null
		});
		const [caps, doc] = await Promise.all([this.store.get().caps ?? this.client.capabilities(), this.client.get(projectId)]);
		this.store.set({
			caps,
			doc,
			shown: doc.project
		});
	}
	/** Applies edits as one step of the history. */
	edit(edits, label) {
		this.push({
			kind: "edit",
			edits,
			label
		});
	}
	undo() {
		this.push({ kind: "undo" });
	}
	redo() {
		this.push({ kind: "redo" });
	}
	/** Takes in a newer revision made elsewhere (another tab), unless this page has edits on their way. */
	/** Another change on the server: an edit (a newer revision), or the same revision drawn otherwise (a new look). */
	async refresh(revision, look) {
		const { doc } = this.store.get();
		const newer = !!doc && (revision > doc.revision || revision === doc.revision && look !== void 0 && look !== doc.look);
		if (!doc || !newer || this.queue.length || this.running) return;
		const fresh = await this.client.get(doc.project.id);
		if (!this.queue.length && !this.running) this.store.set({
			doc: fresh,
			shown: fresh.project
		});
	}
	say(text, tone = "info") {
		this.store.set({ message: {
			text,
			tone
		} });
	}
	track(job) {
		this.store.set((s) => ({ jobs: {
			...s.jobs,
			[job.id]: job
		} }));
	}
	push(step) {
		this.queue.push(step);
		this.store.set((s) => ({
			sending: s.sending + 1,
			message: null,
			shown: step.kind === "edit" && s.shown ? predict(s.shown, step.edits) : s.shown
		}));
		this.run();
	}
	pendingShown() {
		const { doc } = this.store.get();
		if (!doc) return;
		const shown = this.queue.reduce((p, s) => s.kind === "edit" ? predict(p, s.edits) : p, doc.project);
		this.store.set({ shown });
	}
	async run() {
		if (this.running) return;
		this.running = true;
		try {
			while (this.queue.length) {
				const step = this.queue[0];
				const { doc } = this.store.get();
				if (!doc) break;
				const id = doc.project.id;
				try {
					const next = step.kind === "edit" ? await this.client.edit(id, step.edits, doc.revision, step.label) : step.kind === "undo" ? await this.client.undo(id, doc.revision) : await this.client.redo(id, doc.revision);
					this.queue.shift();
					this.store.set({ doc: next });
				} catch (e) {
					this.queue.shift();
					if (e instanceof ApiError && e.status === 409 && e.current) {
						this.queue = [];
						this.store.set({
							doc: e.current,
							message: {
								text: e.message,
								tone: "error"
							}
						});
					} else this.store.set({ message: {
						text: e instanceof Error ? e.message : String(e),
						tone: "error"
					} });
				}
				this.store.set((s) => ({ sending: Math.max(0, s.sending - 1) }));
				this.pendingShown();
			}
		} finally {
			this.running = false;
			this.store.set({ sending: this.queue.length });
		}
	}
};
// ../extensions/editor/web/src/state/keys.ts
/** Keys are shortcuts for what the toolbar's buttons do, while the editor is on the page: wherever the focus is, except
* in a field (typing is never taken) or a dialog over the page (its keys are its own). */
function keyHandler(e) {
	return (ev) => {
		const t = ev.target instanceof Element ? ev.target : null;
		if (ev.defaultPrevented || t?.closest("input, select, textarea, [contenteditable=\"true\"], [role=\"dialog\"]")) return;
		const mod = ev.ctrlKey || ev.metaKey;
		const run = (f) => {
			ev.preventDefault();
			f();
		};
		if (mod && ev.key.toLowerCase() === "z") return run(() => ev.shiftKey ? e.actions.redo() : e.actions.undo());
		if (mod && ev.key.toLowerCase() === "y") return run(() => e.actions.redo());
		if (mod && !ev.shiftKey && !ev.altKey) {
			if (ev.key === "c" && !String(getSelection() ?? "")) return run(() => copy(e));
			if (ev.key === "x") return run(() => cut(e));
			if (ev.key === "v") return run(() => paste(e));
			if (ev.key === "d") return run(() => duplicate(e));
		}
		if (mod) return;
		switch (ev.key) {
			case " ": return run(() => playPause(e));
			case "s":
			case "S": return run(() => split(e));
			case "x":
			case "X": return run(() => toggleCut(e));
			case "Escape":
				if (e.store.get().tool === "cut") return run(() => toggleCut(e));
				return;
			case "Delete":
			case "Backspace": return run(() => remove(e));
			case "t":
			case "T": return run(() => addTransition(e));
			case "f":
			case "F": return run(() => freeze(e));
			case "ArrowLeft": return run(() => step(e, ev.shiftKey ? -10 : -1));
			case "ArrowRight": return run(() => step(e, ev.shiftKey ? 10 : 1));
			case "ArrowUp": return run(() => toCut(e, -1));
			case "ArrowDown": return run(() => toCut(e, 1));
			case "Home": return run(() => seek(e, 0));
			case "End": return run(() => seek(e, 1e400));
			case "+":
			case "=": return run(() => zoom(e, 1.5));
			case "-": return run(() => zoom(e, 1 / 1.5));
		}
	};
}
// ../extensions/editor/web/src/ui/Menu.tsx
/** A menu at the pointer, kept inside the window. A press anywhere else, or Escape, closes it. from: the button that opened
* it, which closes it by itself. */
function Menu({ at, onClose, from }) {
	const box = (0, import__given_react.useRef)(null);
	const [place, setPlace] = (0, import__given_react.useState)({
		x: at.x,
		y: at.y
	});
	(0, import__given_react.useLayoutEffect)(() => {
		const el = box.current;
		if (el) setPlace({
			x: Math.max(4, Math.min(at.x, innerWidth - el.offsetWidth - 4)),
			y: Math.max(4, Math.min(at.y, innerHeight - el.offsetHeight - 4))
		});
	}, [at]);
	(0, import__given_react.useEffect)(() => {
		const away = (ev) => {
			if (!box.current?.contains(ev.target) && !from?.current?.contains(ev.target)) onClose();
		};
		const key = (ev) => {
			if (ev.key === "Escape") {
				ev.stopPropagation();
				onClose();
			}
		};
		document.addEventListener("pointerdown", away, true);
		document.addEventListener("keydown", key, true);
		return () => {
			document.removeEventListener("pointerdown", away, true);
			document.removeEventListener("keydown", key, true);
		};
	}, [onClose, from]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		ref: box,
		className: "reel-menu reel-menu-at",
		role: "menu",
		style: {
			left: place.x,
			top: place.y
		},
		children: at.items.map((x, i) => x === "-" ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("hr", {}, i) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
			type: "button",
			role: "menuitem",
			disabled: x.disabled,
			className: x.danger ? "reel-danger" : void 0,
			onClick: () => {
				onClose();
				x.run();
			},
			children: [x.label, x.keys && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("kbd", {
				"aria-hidden": "true",
				children: x.keys
			})]
		}, i))
	});
}
// ../extensions/editor/web/src/ui/MenuButton.tsx
var import__given_react_dom = (/* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.dom;
})))();
/** A button that opens a menu under it. What the menu holds is asked as it opens. It is drawn over the whole editor, not
* inside whatever the button is in. */
function MenuButton({ icon, tip, items, children }) {
	const anchor = (0, import__given_react.useRef)(null);
	const [at, setAt] = (0, import__given_react.useState)(null);
	const close = (0, import__given_react.useCallback)(() => setAt(null), []);
	const open = () => {
		const r = anchor.current.getBoundingClientRect();
		setAt({
			x: r.left,
			y: r.bottom + 2,
			items: items()
		});
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
		className: "reel-menu-anchor",
		ref: anchor,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
			icon,
			tip,
			active: !!at,
			onClick: () => at ? close() : open(),
			children
		}), at && (0, import__given_react_dom.createPortal)(/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Menu, {
			at,
			onClose: close,
			from: anchor
		}), anchor.current.closest(".reel") ?? document.body)]
	});
}
// ../extensions/editor/web/src/timeline/Fades.tsx
var ROOM = 48;
/** How the clip fades in and out, drawn over its corners, and a handle at each top corner to drag it longer. */
function Fades({ clip, width, ppf, rate, selected }) {
	const e = useEditor();
	const [drag, setDrag] = (0, import__given_react.useState)(null);
	const params = fadeOf(clip)?.params;
	const kept = {
		fade_in: Number(params?.fade_in ?? 0),
		fade_out: Number(params?.fade_out ?? 0)
	};
	const now = drag ? {
		...kept,
		[drag.side]: drag.now
	} : kept;
	const px = (s) => Math.min(width, s * rate * ppf);
	const handle = (side) => {
		const start = side === "fade_in";
		return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
			className: "reel-fade",
			"data-side": side,
			style: start ? { left: px(now[side]) } : { right: px(now[side]) },
			"data-tip": start ? "Fade in" : "Fade out",
			role: "presentation",
			onPointerDown: (ev) => {
				if (ev.button !== 0) return;
				ev.stopPropagation();
				ev.currentTarget.setPointerCapture(ev.pointerId);
				setDrag({
					side,
					x: ev.clientX,
					from: kept[side],
					now: kept[side]
				});
			},
			onPointerMove: (ev) => {
				ev.stopPropagation();
				if (!drag) return;
				const most = Math.max(0, clip.length / rate - kept[start ? "fade_out" : "fade_in"]);
				const to = drag.from + (ev.clientX - drag.x) * (start ? 1 : -1) / ppf / rate;
				setDrag({
					...drag,
					now: Math.round(Math.min(most, 60, Math.max(0, to)) * 10) / 10
				});
			},
			onPointerUp: (ev) => {
				ev.stopPropagation();
				if (drag && drag.now !== drag.from) setFade(e, clip.id, side, drag.now);
				setDrag(null);
			},
			onPointerCancel: () => setDrag(null)
		}, side);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [(now.fade_in > 0 || now.fade_out > 0) && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("svg", {
		className: "reel-fades",
		"aria-hidden": "true",
		children: [now.fade_in > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("polygon", { points: `0,0 ${px(now.fade_in)},0 0,200` }), now.fade_out > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("polygon", { points: `${width},0 ${width - px(now.fade_out)},0 ${width},200` })]
	}), (selected || drag) && width >= ROOM && ["fade_in", "fade_out"].map(handle)] });
}
// ../extensions/editor/web/src/timeline/limits.ts
/** How far a clip's edges can go, and where a drag snaps: plain functions of the project, tested on their own. */
/** The frames an edge of a clip can be moved to: its source's limits, and without ripple its neighbours. */
function edgeRange(track, c, edge, rate, ripple) {
	const step = num(c.speed) / rate;
	const dur = c.facts.duration ? num(c.facts.duration) : 1e400;
	const first = num(c.source_in);
	const last = first + c.length * step;
	const before = c.reversed ? dur - last : first;
	const after = c.reversed ? first : dur - last;
	const room = (seconds) => seconds === 1e400 || step === 0 ? 1e9 : Math.floor(seconds / step + 1e-9);
	const end = c.start + c.length;
	const others = track.clips.filter((x) => x.id !== c.id);
	if (edge === "start") {
		const prev = Math.max(0, ...others.filter((x) => x.start < c.start).map((x) => x.start + x.length));
		return {
			min: ripple ? c.start - room(before) : Math.max(prev, c.start - room(before)),
			max: end - 1
		};
	}
	const next = Math.min(...others.filter((x) => x.start >= end).map((x) => x.start), 1e400);
	return {
		min: c.start + 1,
		max: Math.min(end + room(after), ripple ? 1e400 : next)
	};
}
/** The frames worth snapping to: every clip edge on every track but those of the clips that move, and the playhead. */
function snapPoints(p, playhead, ...except) {
	const points = /* @__PURE__ */ new Set([0, playhead]);
	for (const t of p.tracks) for (const c of t.clips) if (!except.includes(c.id)) {
		points.add(c.start);
		points.add(c.start + c.length);
	}
	return [...points];
}
/** A frame pulled to the nearest point within `reach` frames, or left as it is. */
function snapTo(frame, points, reach) {
	let best = frame;
	let gap = reach + 1;
	for (const p of points) {
		const d = Math.abs(p - frame);
		if (d < gap) {
			gap = d;
			best = p;
		}
	}
	return gap <= reach ? best : frame;
}
/** Where a moved clip lands: its start, or its end, pulled to the nearest point. */
function snapMove(start, length, points, reach) {
	const byStart = snapTo(start, points, reach);
	const byEnd = snapTo(start + length, points, reach) - length;
	const pull = (to) => to === start ? 1e400 : Math.abs(to - start);
	if (pull(byStart) === 1e400 && pull(byEnd) === 1e400) return start;
	return pull(byStart) <= pull(byEnd) ? byStart : byEnd;
}
// ../extensions/editor/web/src/timeline/Media.tsx
/** What a clip shows inside its box: pictures of its source along it, or the shape of its sound. */
var TILE = 80;
function Thumbs({ clip, width, rate }) {
	const e = useEditor();
	const plain = colourOf(clip.media);
	if (plain) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "reel-thumbs",
		"aria-hidden": "true",
		style: {
			background: plain.colour,
			opacity: plain.solid
		}
	});
	if (clip.facts.kind === "audio") return null;
	const n = Math.max(1, Math.min(60, Math.ceil(width / TILE)));
	const tiles = Array.from({ length: n }, (_, i) => {
		const offset = Math.min(clip.length - 1, Math.floor(i * TILE * clip.length / Math.max(width, 1)));
		const at = clip.facts.kind === "image" ? 0 : Math.round(sourceAt(clip, offset, rate) * 10) / 10;
		return e.client.still(clip.media, at, 96);
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "reel-thumbs",
		"aria-hidden": "true",
		children: tiles.map((src, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
			src,
			loading: "lazy",
			decoding: "async",
			alt: "",
			draggable: false,
			style: { left: i * TILE }
		}, i))
	});
}
var PEAKS = /* @__PURE__ */ new Map();
var PER_SECOND = 20;
function Wave({ clip, width, rate }) {
	const e = useEditor();
	const [peaks, setPeaks] = (0, import__given_react.useState)(null);
	(0, import__given_react.useEffect)(() => {
		if (!clip.facts.has_audio) return;
		const key = clip.media;
		if (!PEAKS.has(key)) PEAKS.set(key, e.client.peaks(key, PER_SECOND).catch(() => []));
		let live = true;
		PEAKS.get(key).then((p) => live && setPeaks(p));
		return () => {
			live = false;
		};
	}, [
		clip.media,
		clip.facts.has_audio,
		e
	]);
	if (!peaks?.length || width < 4) return null;
	const columns = Math.min(Math.ceil(width / 2), 2e3);
	const bars = Array.from({ length: columns }, (_, i) => {
		const t = sourceAt(clip, i / columns * clip.length, rate);
		return peaks[Math.min(peaks.length - 1, Math.max(0, Math.floor(t * PER_SECOND)))] ?? 0;
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("svg", {
		className: "reel-wave",
		viewBox: `0 0 ${columns} 100`,
		preserveAspectRatio: "none",
		"aria-hidden": "true",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("path", { d: bars.map((b, i) => `M${i} ${50 - b * 48}V${50 + b * 48}`).join("") })
	});
}
// ../extensions/editor/web/src/timeline/Timeline.tsx
var HEAD = 132;
var ROW = {
	video: 64,
	audio: 44
};
var SNAP_PX = 8;
var EDGE_PX = 8;
var DRAG_PX = 4;
function Timeline() {
	const e = useEditor();
	const shown = useEditorState((s) => s.shown);
	const doc = useEditorState((s) => s.doc);
	const zoomLevel = useEditorState((s) => s.zoom);
	const playhead = useEditorState((s) => s.playhead);
	const playing = useEditorState((s) => s.playing);
	const selection = useEditorState((s) => s.selection);
	const ripple = useEditorState((s) => s.ripple);
	const tool = useEditorState((s) => s.tool);
	const scroller = (0, import__given_react.useRef)(null);
	const rows = (0, import__given_react.useRef)(/* @__PURE__ */ new Map());
	const scrubbing = (0, import__given_react.useRef)(false);
	const [drag, setDrag] = (0, import__given_react.useState)(null);
	const [menu, setMenu] = (0, import__given_react.useState)(null);
	const closeMenu = (0, import__given_react.useCallback)(() => setMenu(null), []);
	const rate = rateOf(shown);
	const ppf = zoomLevel / rate;
	const project = (0, import__given_react.useMemo)(() => drag?.edit && shown ? predict(shown, [drag.edit]) : shown, [drag, shown]);
	const order = (0, import__given_react.useMemo)(() => project ? asShown(project) : [], [project]);
	const length = Math.max(project ? durationOf(project) : 0, Math.ceil(rate * 10));
	const width = (length + rate * 5) * ppf;
	(0, import__given_react.useEffect)(() => {
		const el = scroller.current;
		if (!el || !playing) return;
		const x = playhead * ppf;
		if (x < el.scrollLeft || x > el.scrollLeft + el.clientWidth - HEAD - 40) el.scrollLeft = Math.max(0, x - 80);
	}, [
		playhead,
		playing,
		ppf
	]);
	const held = (0, import__given_react.useRef)(null), was = (0, import__given_react.useRef)(ppf);
	(0, import__given_react.useLayoutEffect)(() => {
		const el = scroller.current, before = was.current;
		was.current = ppf;
		if (!el || before === ppf) return;
		const seen = el.clientWidth - HEAD, line = e.store.get().playhead * before - el.scrollLeft;
		const at = held.current ?? (line >= 0 && line <= seen ? {
			frame: e.store.get().playhead,
			x: line
		} : {
			frame: (el.scrollLeft + seen / 2) / before,
			x: seen / 2
		});
		held.current = null;
		const to = Math.max(0, at.frame * ppf - at.x);
		el.firstElementChild.style.minWidth = `max(100%, ${el.clientWidth + to}px)`;
		el.scrollLeft = to;
	}, [ppf, e]);
	(0, import__given_react.useEffect)(() => {
		const el = scroller.current;
		if (!el) return;
		const wheel = (ev) => {
			if (!ev.ctrlKey && !ev.metaKey) return;
			ev.preventDefault();
			const x = ev.clientX - el.getBoundingClientRect().left - HEAD;
			held.current = x >= 0 ? {
				frame: (x + el.scrollLeft) / was.current,
				x
			} : null;
			zoom(e, Math.exp(-Math.max(-60, Math.min(60, ev.deltaY)) * .004));
		};
		el.addEventListener("wheel", wheel, { passive: false });
		return () => el.removeEventListener("wheel", wheel);
	}, [e, !project || !doc]);
	const frameAt = (clientX) => {
		const el = scroller.current;
		return Math.max(0, Math.round((clientX - el.getBoundingClientRect().left - HEAD + el.scrollLeft) / ppf));
	};
	const trackAt = (clientY, kind) => {
		for (const t of order) {
			const r = rows.current.get(t.id)?.getBoundingClientRect();
			if (r && clientY >= r.top && clientY < r.bottom) return t.kind === kind ? t : null;
		}
		return null;
	};
	const press = (ev, kind, track, clip) => {
		if (ev.button !== 0) return;
		ev.stopPropagation();
		if (tool === "cut") {
			const at = frameAt(ev.clientX);
			if (at > clip.start && at < clip.start + clip.length) e.actions.edit([{
				edit: "split",
				clip: clip.id,
				at
			}]);
			return;
		}
		if (kind !== "move" && !ripple && track.transitions.some((t) => (kind === "start" ? t.right : t.left) === clip.id)) {
			e.actions.say("That edge has a transition. Turn on Ripple to trim it.");
			return;
		}
		const s = e.store.get();
		const add = ev.ctrlKey || ev.metaKey || ev.shiftKey;
		const already = s.selection.clips.includes(clip.id);
		if (add) e.store.set({ selection: {
			clips: already ? s.selection.clips.filter((x) => x !== clip.id) : [...s.selection.clips, clip.id],
			transition: null
		} });
		else if (!already) e.store.set({ selection: {
			clips: [clip.id],
			transition: null
		} });
		ev.target.setPointerCapture(ev.pointerId);
		setDrag({
			kind,
			clip,
			track,
			x: ev.clientX,
			y: ev.clientY,
			moved: false,
			alone: !add,
			edit: null
		});
	};
	const move = (ev) => {
		if (!drag || !shown) return;
		const dx = ev.clientX - drag.x;
		if (!drag.moved && Math.abs(dx) < DRAG_PX && Math.abs(ev.clientY - drag.y) < DRAG_PX) return;
		const s = e.store.get();
		const together = drag.kind === "move" && s.selection.clips.length > 1 && s.selection.clips.includes(drag.clip.id) ? s.selection.clips : null;
		const points = s.snap ? snapPoints(shown, s.playhead, ...together ?? [drag.clip.id]) : [];
		const reach = SNAP_PX / ppf;
		const c = drag.clip;
		let edit;
		if (together) {
			const first = Math.min(...shown.tracks.flatMap((t) => t.clips.filter((x) => together.includes(x.id)).map((x) => x.start)));
			const by = Math.max(-first, snapMove(c.start + Math.round(dx / ppf), c.length, points, reach) - c.start);
			edit = by ? {
				edit: "shift",
				clips: together,
				by
			} : null;
		} else if (drag.kind === "move") {
			const target = trackAt(ev.clientY, drag.track.kind) ?? drag.track;
			const start = Math.max(0, snapMove(c.start + Math.round(dx / ppf), c.length, points, reach));
			edit = start === c.start && target.id === drag.track.id ? null : {
				edit: "move",
				clip: c.id,
				start,
				...target.id !== drag.track.id ? { track: target.id } : {}
			};
		} else {
			const { min, max } = edgeRange(drag.track, c, drag.kind, rate, s.ripple);
			const from = drag.kind === "start" ? c.start : c.start + c.length;
			const to = Math.min(max, Math.max(min, snapTo(from + Math.round(dx / ppf), points, reach)));
			edit = to === from ? null : {
				edit: "trim",
				clip: c.id,
				edge: drag.kind,
				to,
				ripple: s.ripple
			};
		}
		setDrag({
			...drag,
			moved: true,
			edit
		});
	};
	const release = (ev) => {
		if (drag?.edit) e.actions.edit([drag.edit]);
		else if (drag && !drag.moved && drag.kind === "move" && drag.alone && ev.type === "pointerup") {
			e.store.set({
				playing: false,
				selection: {
					clips: [drag.clip.id],
					transition: null
				}
			});
			seek(e, frameAt(ev.clientX));
		}
		setDrag(null);
	};
	const scrub = (ev) => {
		if (ev.button !== 0) return;
		ev.currentTarget.setPointerCapture(ev.pointerId);
		scrubbing.current = true;
		e.store.set({ playing: false });
		if (ev.type === "pointerdown" && !ev.currentTarget.dataset.playhead) seek(e, frameAt(ev.clientX));
	};
	/** The playhead follows the pointer: to the nearest cut with Snap on, and past the edge of what is seen. */
	const follow = (ev) => {
		ev.stopPropagation();
		if (drag) return move(ev);
		if (!scrubbing.current || !shown) return;
		const el = scroller.current, r = el.getBoundingClientRect(), left = r.left + HEAD;
		if (ev.clientX > r.right - 16) el.scrollLeft += 12;
		else if (ev.clientX < left && el.scrollLeft > 0) el.scrollLeft -= 12;
		const to = frameAt(Math.min(r.right, Math.max(left, ev.clientX)));
		seek(e, e.store.get().snap ? snapTo(to, snapPoints(shown, 0, ""), SNAP_PX / ppf) : to);
	};
	const settle = (ev) => {
		ev.stopPropagation();
		scrubbing.current = false;
		if (drag) release(ev);
	};
	const moves = {
		onPointerMove: follow,
		onPointerUp: settle,
		onPointerCancel: settle
	};
	/** The playhead's line is held anywhere. Where it stands on an edge of a chosen clip, that edge is held instead. */
	const hold = (ev) => {
		const at = (ev.clientX - scroller.current.getBoundingClientRect().left - HEAD + scroller.current.scrollLeft) / ppf, near = EDGE_PX / ppf;
		for (const t of order) {
			const r = rows.current.get(t.id)?.getBoundingClientRect();
			if (!r || ev.clientY < r.top || ev.clientY >= r.bottom) continue;
			for (const c of t.clips) {
				if (!selection.clips.includes(c.id) || at < c.start || at > c.start + c.length) continue;
				const kind = at - c.start < near ? "start" : c.start + c.length - at < near ? "end" : null;
				if (kind) return press(ev, kind, t, c);
			}
		}
		scrub(ev);
	};
	const clipMenu = (ev, track, clip) => {
		ev.preventDefault();
		ev.stopPropagation();
		const at = frameAt(ev.clientX), s = e.store.get(), has = clip.facts.has_audio && num(clip.speed) !== 0;
		if (!s.selection.clips.includes(clip.id)) e.store.set({ selection: {
			clips: [clip.id],
			transition: null
		} });
		setMenu({
			x: ev.clientX,
			y: ev.clientY,
			items: [
				{
					label: "Split here",
					disabled: at <= clip.start || at >= clip.start + clip.length,
					run: () => e.actions.edit([{
						edit: "split",
						clip: clip.id,
						at
					}])
				},
				"-",
				{
					label: "Cut",
					keys: "Ctrl+X",
					run: () => cut(e)
				},
				{
					label: "Copy",
					keys: "Ctrl+C",
					run: () => copy(e)
				},
				{
					label: "Paste here",
					disabled: !s.copied.length,
					run: () => paste(e, at)
				},
				{
					label: "Duplicate",
					keys: "Ctrl+D",
					run: () => duplicate(e)
				},
				"-",
				{
					label: clip.silent ? "Turn the sound on" : "Mute",
					disabled: !has,
					run: () => silence(e, clip.id, !clip.silent)
				},
				...track.kind === "video" ? [{
					label: "Separate the sound",
					disabled: !has || !!clip.silent,
					run: () => separateSound(e, clip.id)
				}] : [],
				{
					label: "Select what follows",
					run: () => e.store.set({ selection: {
						clips: track.clips.filter((c) => c.start >= clip.start).map((c) => c.id),
						transition: null
					} })
				},
				"-",
				{
					label: "Delete",
					keys: "Del",
					danger: true,
					run: () => remove(e)
				}
			]
		});
	};
	const laneMenu = (ev, track) => {
		ev.preventDefault();
		const at = frameAt(ev.clientX), after = track.clips.filter((c) => c.start > at);
		const gap = after.length ? Math.min(...after.map((c) => c.start)) - Math.max(0, ...track.clips.filter((c) => c.start <= at).map((c) => c.start + c.length)) : 0;
		setMenu({
			x: ev.clientX,
			y: ev.clientY,
			items: [{
				label: "Paste here",
				disabled: !e.store.get().copied.length,
				run: () => paste(e, at)
			}, {
				label: "Close the gap",
				disabled: gap <= 0,
				run: () => e.actions.edit([{
					edit: "shift",
					clips: after.map((c) => c.id),
					by: -gap
				}], "Close the gap")
			}]
		});
	};
	if (!project || !doc) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", { className: "reel-timeline" });
	const chosen = new Set(selection.clips);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: "reel-timeline",
		"aria-label": "Timeline",
		"data-tool": tool,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "reel-timeline-bar",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "zoomOut",
						tip: "Zoom out (−)",
						onClick: () => zoom(e, 1 / 1.5)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "zoomIn",
						tip: "Zoom in (+)",
						onClick: () => zoom(e, 1.5)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "fit",
						tip: "Fit the timeline",
						onClick: () => {
							const el = scroller.current;
							if (el) e.store.set({ zoom: Math.max(2, (el.clientWidth - HEAD - 24) / Math.max(1, durationOf(project)) * rate) });
						}
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
						className: "reel-dim",
						children: [
							project.width,
							"×",
							project.height,
							" · ",
							Number(rate.toFixed(3)),
							" fps"
						]
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "reel-scroller",
				ref: scroller,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "reel-lanes",
					style: { width: width + HEAD },
					onPointerDown: (ev) => {
						if (ev.target === ev.currentTarget) scrub(ev);
					},
					...moves,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "reel-ruler",
							onPointerDown: scrub,
							...moves,
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
									className: "reel-corner",
									style: { width: HEAD }
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Ticks, {
									length: length + rate * 5,
									rate,
									ppf
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("i", {
									className: "reel-tip",
									style: { left: HEAD + playhead * ppf },
									"aria-hidden": "true"
								})
							]
						}),
						order.map((t, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: `reel-row reel-row-${t.kind}${t.hidden || t.muted ? " reel-row-off" : ""}`,
							style: { height: ROW[t.kind] },
							ref: (el) => {
								if (el) rows.current.set(t.id, el);
								else rows.current.delete(t.id);
							},
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TrackHead, {
								track: t,
								name: trackName(project, t),
								top: order[i - 1]?.kind !== t.kind,
								bottom: order[i + 1]?.kind !== t.kind
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "reel-lane",
								onPointerDown: (ev) => {
									if (ev.button === 0) e.store.set({ selection: {
										clips: [],
										transition: null
									} });
									scrub(ev);
								},
								...moves,
								onContextMenu: (ev) => laneMenu(ev, t),
								children: [t.clips.map((c) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ClipBox, {
									clip: c,
									track: t,
									ppf,
									rate,
									selected: chosen.has(c.id),
									ghost: !!drag?.moved && drag.clip.id === c.id,
									onPress: press,
									onMove: move,
									onRelease: release,
									onMenu: clipMenu
								}, c.id)), t.transitions.map((x) => {
									const b = t.clips.find((c) => c.id === x.right);
									if (!b) return null;
									return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
										className: `reel-transition${selection.transition === x.id ? " reel-selected" : ""}`,
										style: {
											left: b.start * ppf,
											width: Math.max(6, x.length * ppf)
										},
										"data-tip": `${x.kind.replace(/_/g, " ")} · ${timecode(x.length, rate)}`,
										"aria-label": `Transition: ${x.kind.replace(/_/g, " ")}`,
										onPointerDown: (ev) => {
											ev.stopPropagation();
											e.store.set({ selection: {
												clips: [],
												transition: x.id
											} });
										}
									}, x.id);
								})]
							})]
						}, t.id)),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "reel-playhead",
							"data-playhead": "true",
							style: { left: HEAD + playhead * ppf },
							"aria-hidden": "true",
							onPointerDown: hold,
							...moves
						})
					]
				})
			}),
			menu && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Menu, {
				at: menu,
				onClose: closeMenu
			})
		]
	});
}
function durationOf(p) {
	return Math.max(0, ...p.tracks.flatMap((t) => t.clips.map((c) => c.start + c.length)));
}
function trackName(p, t) {
	return `${t.kind === "video" ? "V" : "A"}${p.tracks.filter((x) => x.kind === t.kind).findIndex((x) => x.id === t.id) + 1}`;
}
function TrackHead({ track, name, top, bottom }) {
	const e = useEditor();
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "reel-head",
		style: { width: HEAD },
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", { children: name }),
			track.kind === "video" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: track.hidden ? "eyeOff" : "eye",
				tip: track.hidden ? "Show the track" : "Hide the track",
				active: track.hidden,
				onClick: () => e.actions.edit([{
					edit: "set_track",
					track: track.id,
					hidden: !track.hidden
				}])
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: track.muted ? "mute" : "sound",
				tip: track.muted ? "Turn the sound on" : "Mute the track",
				active: track.muted,
				onClick: () => e.actions.edit([{
					edit: "set_track",
					track: track.id,
					muted: !track.muted
				}])
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MenuButton, {
				icon: "more",
				tip: `More for ${name}`,
				items: () => [
					{
						label: "Move up",
						disabled: top,
						run: () => moveTrack(e, track.id, -1)
					},
					{
						label: "Move down",
						disabled: bottom,
						run: () => moveTrack(e, track.id, 1)
					},
					"-",
					{
						label: "Remove the track",
						danger: true,
						run: () => e.actions.edit([{
							edit: "remove_track",
							track: track.id
						}])
					}
				]
			})
		]
	});
}
function ClipBox({ clip, track, ppf, rate, selected, ghost, onPress, onMove, onRelease, onMenu }) {
	const e = useEditor();
	const width = Math.max(2, clip.length * ppf);
	const speed = num(clip.speed);
	const name = clipName(clip, e.host);
	const stop = (f) => (ev) => {
		ev.stopPropagation();
		f(ev);
	};
	const handlers = {
		onPointerMove: stop(onMove),
		onPointerUp: stop(onRelease),
		onPointerCancel: stop(onRelease)
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: `reel-clip reel-clip-${track.kind}${selected ? " reel-selected" : ""}${ghost ? " reel-dragging" : ""}`,
		style: {
			left: clip.start * ppf,
			width
		},
		role: "button",
		"aria-pressed": selected,
		"aria-label": name,
		tabIndex: -1,
		onPointerDown: (ev) => onPress(ev, "move", track, clip),
		...handlers,
		onContextMenu: (ev) => onMenu(ev, track, clip),
		children: [
			track.kind === "video" ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Thumbs, {
				clip,
				width,
				rate
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Wave, {
				clip,
				width,
				rate
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Fades, {
				clip,
				width,
				ppf,
				rate,
				selected
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
				className: "reel-clip-label",
				children: [
					name,
					speed === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("em", { children: "held" }) : speed !== 1 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("em", { children: [Number(speed.toFixed(2)), "×"] }),
					clip.reversed && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("em", { children: "reversed" }),
					clip.silent && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("em", { children: "muted" }),
					clip.effects.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("em", { children: ["fx ", clip.effects.length] })
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: "reel-edge reel-edge-start",
				onPointerDown: (ev) => onPress(ev, "start", track, clip),
				...handlers,
				"aria-hidden": "true"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: "reel-edge reel-edge-end",
				onPointerDown: (ev) => onPress(ev, "end", track, clip),
				...handlers,
				"aria-hidden": "true"
			})
		]
	});
}
function Ticks({ length, rate, ppf }) {
	const pxPerSecond = ppf * rate;
	const every = [
		.1,
		.25,
		.5,
		1,
		2,
		5,
		10,
		15,
		30,
		60,
		120,
		300,
		600
	].find((s) => s * pxPerSecond >= 70) ?? 1200;
	const n = Math.ceil(length / rate / every);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "reel-ticks",
		children: Array.from({ length: n + 1 }, (_, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
			style: { left: i * every * pxPerSecond },
			children: timecode(Math.round(i * every * rate), rate)
		}, i))
	});
}
// ../extensions/editor/web/src/ui/Progress.tsx
/** How far some work has got, 0..1, with its label. */
function Progress({ value, label }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "reel-progress",
		role: "progressbar",
		"aria-label": label,
		"aria-valuenow": Math.round(value * 100),
		"aria-valuemin": 0,
		"aria-valuemax": 100,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { style: { width: `${Math.round(value * 100)}%` } })
	});
}
// ../extensions/editor/web/src/ui/TextField.tsx
/** Text typed in, taken on Enter or when the field is left; Escape puts back what was there. */
function TextField({ label, value, onChange, placeholder }) {
	const [text, setText] = (0, import__given_react.useState)(value);
	(0, import__given_react.useEffect)(() => setText(value), [value]);
	const commit = () => {
		const t = text.trim();
		if (!t) return setText(value);
		if (t !== value) onChange(t);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
		className: "reel-text",
		"aria-label": label,
		value: text,
		placeholder,
		onChange: (e) => setText(e.target.value),
		onBlur: commit,
		onKeyDown: (e) => {
			if (e.key === "Enter") e.target.blur();
			if (e.key === "Escape") setText(value);
		}
	});
}
// ../extensions/editor/web/src/Toolbar.tsx
function Toolbar({ onProject }) {
	const e = useEditor();
	const name = useEditorState((s) => s.shown?.name ?? "");
	const undo = useEditorState((s) => s.doc?.undo ?? null);
	const redo = useEditorState((s) => s.doc?.redo ?? null);
	const ripple = useEditorState((s) => s.ripple);
	const snap = useEditorState((s) => s.snap);
	const splittable = useEditorState(() => canSplit(e));
	const frozen = useEditorState(() => freezable(e)?.id ?? null);
	const anything = useEditorState((s) => selectedClips(s).length > 0 || !!s.selection.transition);
	const chosen = useEditorState((s) => selectedClips(s).length > 0);
	const cutting = useEditorState((s) => s.tool === "cut");
	const copied = useEditorState((s) => s.copied.length > 0);
	const pair = useEditorState(() => !!touchingPair(e));
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
		className: "reel-toolbar",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "list",
				tip: "All projects",
				onClick: () => onProject(null)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TextField, {
				label: "Project name",
				value: name,
				onChange: (to) => e.actions.edit([{
					edit: "rename",
					to
				}])
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "reel-sep" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "undo",
				tip: undo ? `Undo ${undo}` : "Nothing to undo",
				disabled: !undo,
				onClick: () => e.actions.undo()
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "redo",
				tip: redo ? `Redo ${redo}` : "Nothing to redo",
				disabled: !redo,
				onClick: () => e.actions.redo()
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "reel-sep" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MenuButton, {
				icon: "plus",
				tip: "Add at the playhead",
				items: () => [
					...e.host.pickMedia ? [{
						label: "Videos or pictures…",
						run: () => void addMedia(e)
					}] : [],
					{
						label: "Music or a sound…",
						run: () => void addSound(e)
					},
					{
						label: "Title",
						run: () => addTitle(e)
					},
					"-",
					{
						label: "Video track",
						run: () => addTrack(e, "video")
					},
					{
						label: "Audio track",
						run: () => addTrack(e, "audio")
					}
				],
				children: "Add"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "scissors",
				tip: "Cut where you click (X)",
				active: cutting,
				onClick: () => toggleCut(e)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "split",
				tip: "Split at the playhead (S)",
				disabled: !splittable,
				onClick: () => split(e)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "freeze",
				tip: "Hold the frame under the playhead for two seconds (F)",
				disabled: !frozen,
				onClick: () => freeze(e)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "copy",
				tip: "Copy (Ctrl+C)",
				disabled: !chosen,
				onClick: () => copy(e)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "paste",
				tip: "Paste at the playhead (Ctrl+V)",
				disabled: !copied,
				onClick: () => paste(e)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "trash",
				tip: "Delete (Del)",
				disabled: !anything,
				onClick: () => remove(e)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "transition",
				tip: "Transition between the two clips (T)",
				disabled: !pair,
				onClick: () => addTransition(e)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "join",
				tip: "Join the two parts",
				disabled: !pair,
				onClick: () => join(e)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "reel-sep" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Toggle, {
				label: "Ripple",
				tip: "Trimming or deleting a clip moves what follows on its track, so no gap opens.",
				value: ripple,
				onChange: (v) => e.store.set({ ripple: v })
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Toggle, {
				label: "Snap",
				tip: "A dragged clip or edge lines up with nearby clip edges and the playhead.",
				value: snap,
				onChange: (v) => e.store.set({ snap: v })
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "reel-grow" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ExportButton, {})
		]
	});
}
function ExportButton() {
	const e = useEditor();
	const project = useEditorState((s) => s.doc?.project.id);
	const job = useEditorState((s) => Object.values(s.jobs).find((j) => j.kind === "export" && j.project === project && (j.state === "waiting" || j.state === "running")));
	const jobs = useEditorState((s) => s.jobs);
	const finished = (0, import__given_react.useMemo)(() => Object.values(jobs).filter((j) => j.kind === "export" && j.project === project && !["waiting", "running"].includes(j.state)), [jobs, project]);
	const empty = useEditorState((s) => !s.doc?.duration);
	const [starting, setStarting] = (0, import__given_react.useState)(false);
	const told = (0, import__given_react.useRef)(/* @__PURE__ */ new Set());
	(0, import__given_react.useEffect)(() => {
		for (const j of finished) {
			if (told.current.has(j.id)) continue;
			told.current.add(j.id);
			if (j.state === "done") {
				if (e.host.onExported && typeof j.result === "string") e.host.onExported(j.result);
				else e.actions.say("The video was exported.");
			} else if (j.state === "failed") e.actions.say(j.error ?? "The export failed.", "error");
		}
	}, [e, finished]);
	if (job) return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
		className: "reel-export",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Progress, {
				value: job.progress,
				label: "Export"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: job.state === "waiting" ? "Waiting" : `${Math.round(job.progress * 100)}%` }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				icon: "close",
				tip: "Cancel the export",
				onClick: () => void e.client.cancel(job.id).then((j) => e.actions.track(j))
			})
		]
	});
	const start = async () => {
		if (!project) return;
		setStarting(true);
		try {
			const j = await e.client.exportVideo(project);
			told.current.delete(j.id);
			e.actions.track(j);
		} catch (err) {
			e.actions.say(err instanceof Error ? err.message : String(err), "error");
		} finally {
			setStarting(false);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
		icon: "export",
		tone: "primary",
		tip: "Render the video to the library",
		disabled: empty,
		busy: starting,
		onClick: () => void start(),
		children: "Export"
	});
}
// ../extensions/editor/web/src/viewer/Frame.tsx
/**
* One rendered frame. The picture shown stays until the next one has arrived, so moving the playhead never blanks the
* view; a request made obsolete by a newer one is dropped, and none is made while the playhead is still moving.
*/
function Frame({ src }) {
	const [shown, setShown] = (0, import__given_react.useState)(null);
	const [loading, setLoading] = (0, import__given_react.useState)(false);
	(0, import__given_react.useEffect)(() => {
		let current = true;
		const img = new Image();
		const spinner = setTimeout(() => current && setLoading(true), 150);
		img.onload = () => {
			if (current) {
				setShown(src);
				setLoading(false);
			}
		};
		img.onerror = () => current && setLoading(false);
		const ask = setTimeout(() => {
			img.src = src;
		}, 40);
		return () => {
			current = false;
			clearTimeout(spinner);
			clearTimeout(ask);
			img.src = "";
		};
	}, [src]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [shown && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
		className: "reel-frame",
		src: shown,
		alt: "",
		draggable: false
	}), loading && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
		className: "reel-spinner reel-over",
		"aria-label": "Loading the frame"
	})] });
}
// ../extensions/editor/web/src/viewer/TimeField.tsx
/** Where the playhead is, and a field to type where it should go: "12" seconds, "1:05", or with frames, "1:05.12". */
function TimeField() {
	const e = useEditor();
	const rate = useEditorState((s) => rateOf(s.shown));
	const playhead = useEditorState((s) => s.playhead);
	const [typed, setTyped] = (0, import__given_react.useState)(null);
	const go = () => {
		const to = typed == null ? null : frameOf(typed, rate);
		if (to != null) {
			e.store.set({ playing: false });
			seek(e, to);
		}
		setTyped(null);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
		"data-tip": "Go to a time",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
			className: "reel-at",
			"aria-label": "Go to a time",
			value: typed ?? timecode(playhead, rate),
			onFocus: (ev) => {
				setTyped(timecode(playhead, rate));
				ev.target.select();
			},
			onChange: (ev) => setTyped(ev.target.value),
			onBlur: go,
			onKeyDown: (ev) => {
				if (ev.key === "Enter") ev.currentTarget.blur();
				if (ev.key === "Escape") {
					setTyped(null);
					const el = ev.currentTarget;
					setTimeout(() => el.blur());
				}
			}
		})
	});
}
// ../extensions/editor/web/src/viewer/Viewer.tsx
/** Preview widths: few, so sections rendered at one serve every window size near it. */
var WIDTHS = [
	320,
	480,
	640,
	960,
	1280,
	1920
];
function Viewer() {
	const e = useEditor();
	const doc = useEditorState((s) => s.doc);
	const playing = useEditorState((s) => s.playing);
	const playhead = useEditorState((s) => s.playhead);
	const box = (0, import__given_react.useRef)(null);
	const video = (0, import__given_react.useRef)(null);
	const [width, setWidth] = (0, import__given_react.useState)(640);
	const [waiting, setWaiting] = (0, import__given_react.useState)(false);
	const rate = rateOf(doc?.project ?? null);
	(0, import__given_react.useEffect)(() => {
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
	(0, import__given_react.useEffect)(() => {
		const v = video.current;
		if (!playing || !v || !doc) return;
		let stop = false;
		let hls = null;
		let frame = 0;
		const from = e.store.get().playhead / rate;
		const url = e.client.playlist(doc.project.id, Math.min(width, doc.project.width), doc.revision, doc.look);
		const follow = () => {
			if (stop) return;
			if (!v.paused) e.store.set({ playhead: Math.min(doc.duration - 1, Math.round(v.currentTime * rate)) });
			frame = requestAnimationFrame(follow);
		};
		const begin = () => {
			v.currentTime = from;
			v.play().catch(() => void 0);
			setWaiting(false);
		};
		setWaiting(true);
		v.onended = () => e.store.set({ playing: false });
		v.onwaiting = () => setWaiting(true);
		v.onplaying = () => setWaiting(false);
		(async () => {
			if (v.canPlayType("application/vnd.apple.mpegurl")) {
				v.src = url;
				v.onloadedmetadata = begin;
			} else {
				const { default: Hls } = await import("./packages-DFljuJ_c.js");
				if (stop) return;
				const h = new Hls({
					maxBufferLength: 10,
					backBufferLength: 10,
					startPosition: from
				});
				hls = h;
				h.on(Hls.Events.ERROR, (_ev, data) => {
					if (data.fatal) {
						e.actions.say("The preview could not be played.", "error");
						e.store.set({ playing: false });
					}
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
			v.removeAttribute("src");
			v.load();
			setWaiting(false);
		};
	}, [
		playing,
		doc?.revision,
		doc?.look,
		doc?.project.id,
		width,
		rate,
		e
	]);
	const end = Math.max(0, (doc?.duration ?? 1) - 1);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: "reel-viewer",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "reel-screen",
			ref: box,
			style: { aspectRatio: doc ? `${doc.project.width} / ${doc.project.height}` : "16 / 9" },
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("video", {
					ref: video,
					playsInline: true,
					hidden: !playing
				}),
				!playing && doc && doc.duration > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Frame, { src: e.client.frame(doc.project.id, Math.min(playhead, end), Math.min(width, doc.project.width), doc.revision, doc.look) }),
				doc && doc.duration === 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "reel-empty",
					children: "The timeline is empty. Add media to start."
				}),
				playing && waiting && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "reel-spinner reel-over",
					"aria-label": "Loading the preview"
				})
			]
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "reel-transport",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "first",
					tip: "To the start",
					onClick: () => seek(e, 0)
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "prevCut",
					tip: "Cut before (↑)",
					onClick: () => toCut(e, -1)
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "back",
					tip: "One frame back (←)",
					onClick: () => step(e, -1)
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: playing ? "pause" : "play",
					tip: playing ? "Pause (Space)" : "Play (Space)",
					disabled: !doc?.duration,
					onClick: () => playPause(e)
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "forward",
					tip: "One frame on (→)",
					onClick: () => step(e, 1)
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "nextCut",
					tip: "Next cut (↓)",
					onClick: () => toCut(e, 1)
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "last",
					tip: "To the end",
					onClick: () => seek(e, end)
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SaveFrame, {}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
					className: "reel-time",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TimeField, {}),
						" ",
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "reel-dim",
							children: ["/ ", timecode(doc?.duration ?? 0, rate)]
						})
					]
				})
			]
		})]
	});
}
/** The frame under the playhead, at the project's full size, as a picture of its own in the host's library. */
function SaveFrame() {
	const e = useEditor();
	const doc = useEditorState((s) => s.doc);
	const [saving, setSaving] = (0, import__given_react.useState)(false);
	const save = async () => {
		if (!doc) return;
		setSaving(true);
		try {
			const { media } = await e.client.saveFrame(doc.project.id, e.store.get().playhead);
			if (e.host.onFrameSaved) e.host.onFrameSaved(media);
			else e.actions.say("The frame was saved as a picture.");
		} catch (err) {
			e.actions.say(err instanceof Error ? err.message : String(err), "error");
		} finally {
			setSaving(false);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
		icon: "camera",
		tip: "Save this frame as a picture",
		disabled: !doc?.duration,
		busy: saving,
		onClick: () => void save()
	});
}
// ../extensions/editor/web/src/Sounds.tsx
var length = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
/** The music and recordings the editor keeps: one is chosen (commands.pickSound), and more are brought from this computer. */
function Sounds() {
	const e = useEditor();
	const answer = useEditorState((s) => s.pickingSound);
	return answer ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Picker, { onPick: (media) => {
		e.store.set({ pickingSound: null });
		answer(media);
	} }, "sounds") : null;
}
function Picker({ onPick }) {
	const e = useEditor();
	const [list, setList] = (0, import__given_react.useState)(null);
	const [error, setError] = (0, import__given_react.useState)(null);
	const [coming, setComing] = (0, import__given_react.useState)(0);
	const [heard, setHeard] = (0, import__given_react.useState)(null);
	const box = (0, import__given_react.useRef)(null);
	const file = (0, import__given_react.useRef)(null);
	const failed = (0, import__given_react.useCallback)((err) => setError(err instanceof Error ? err.message : String(err)), []);
	const read = (0, import__given_react.useCallback)(() => e.client.sounds().then(setList, failed), [e, failed]);
	(0, import__given_react.useEffect)(() => {
		read();
		box.current?.focus();
	}, [read]);
	const bring = async (files) => {
		setError(null);
		setComing((n) => n + files.length);
		for (const f of files) {
			await e.client.addSound(f).then((s) => setList((l) => [s, ...l ?? []]), failed);
			setComing((n) => n - 1);
		}
	};
	const forget = async (s) => {
		setError(null);
		if (heard === s.media) setHeard(null);
		setList((l) => l?.filter((x) => x.media !== s.media) ?? null);
		await e.client.removeSound(s.media).catch((err) => {
			failed(err);
			read();
		});
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "reel-cover",
		onPointerDown: (ev) => {
			if (ev.target === ev.currentTarget) onPick(null);
		},
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "reel-dialog",
			role: "dialog",
			"aria-label": "Music and sounds",
			tabIndex: -1,
			ref: box,
			onKeyDown: (ev) => {
				if (ev.key === "Escape") onPick(null);
			},
			onDragOver: (ev) => ev.preventDefault(),
			onDrop: (ev) => {
				ev.preventDefault();
				bring([...ev.dataTransfer.files]);
			},
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: "Music and sounds" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "plus",
						tone: "primary",
						busy: coming > 0,
						onClick: () => file.current?.click(),
						children: "From this computer…"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "close",
						tip: "Close",
						onClick: () => onPick(null)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
						ref: file,
						type: "file",
						accept: "audio/*,video/*",
						multiple: true,
						hidden: true,
						"aria-label": "Sound files",
						onChange: (ev) => {
							bring([...ev.target.files ?? []]);
							ev.target.value = "";
						}
					})
				] }),
				error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "reel-error",
					role: "alert",
					children: error
				}),
				!list && !error && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
					className: "reel-dim",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "reel-spinner" }), " Loading…"]
				}),
				list?.length === 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "reel-dim",
					children: "No sounds yet."
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", { children: list?.map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: heard === s.media ? "pause" : "play",
						tip: heard === s.media ? `Stop ${s.name}` : `Listen to ${s.name}`,
						onClick: () => setHeard(heard === s.media ? null : s.media)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
						type: "button",
						className: "reel-project",
						onClick: () => onPick(s.media),
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", { children: s.name }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "reel-dim",
							children: length(num(s.facts.duration))
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						icon: "trash",
						tip: `Delete ${s.name}`,
						onClick: () => void forget(s)
					})
				] }, s.media)) }),
				heard && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("audio", {
					src: e.client.soundFile(heard),
					autoPlay: true,
					onEnded: () => setHeard(null)
				}, heard)
			]
		})
	});
}
// ../extensions/editor/web/src/StatusBar.tsx
/** One line at the bottom: preparing still under way, and what the last action could not do, or what it finished. */
function StatusBar() {
	const message = useEditorState((s) => s.message);
	const sending = useEditorState((s) => s.sending);
	const preparing = useEditorState((s) => {
		const id = s.doc?.project.id;
		return Object.values(s.jobs).find((j) => j.kind === "prepare" && j.project === id && (j.state === "waiting" || j.state === "running")) ?? null;
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("footer", {
		className: "reel-status",
		"aria-live": "polite",
		children: [
			preparing && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
				className: "reel-preparing",
				"data-tip": "Preview unsteady until done",
				children: [
					preparing.label,
					"… ",
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Progress, {
						value: preparing.progress,
						label: preparing.label
					})
				]
			}),
			sending > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: "reel-spinner",
				"aria-label": "Saving"
			}),
			message && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: message.tone === "error" ? "reel-error" : void 0,
				children: message.text
			})
		]
	});
}
// ../extensions/editor/web/src/VideoEditor.tsx
/** The video editor's page. Everything it needs comes in through its props. */
function VideoEditor({ host, project, onProject, onName, theme }) {
	const editor = (0, import__given_react.useMemo)(() => {
		const store = new Store();
		const client = new Client(host);
		return {
			host,
			client,
			store,
			actions: new Actions(store, client)
		};
	}, [host]);
	const style = (0, import__given_react.useMemo)(() => {
		const t = {
			...DARK,
			...theme
		};
		return Object.fromEntries(Object.entries(t).map(([k, v]) => [`--reel-${k}`, v]));
	}, [theme]);
	(0, import__given_react.useEffect)(() => {
		if (!project) return;
		editor.actions.open(project).catch((e) => editor.actions.say(e instanceof Error ? e.message : String(e), "error"));
	}, [editor, project]);
	const named = (0, import__given_react.useRef)(onName);
	named.current = onName;
	(0, import__given_react.useEffect)(() => {
		let last = "";
		const tell = () => {
			const p = editor.store.get().shown;
			if (p && p.id === project && p.name !== last) named.current?.(last = p.name);
		};
		tell();
		return editor.store.subscribe(tell);
	}, [editor, project]);
	(0, import__given_react.useEffect)(() => {
		const onKey = keyHandler(editor);
		window.addEventListener("keydown", onKey);
		return () => window.removeEventListener("keydown", onKey);
	}, [editor]);
	(0, import__given_react.useEffect)(() => {
		if (typeof EventSource === "undefined") return;
		const source = new EventSource(editor.client.events());
		source.addEventListener("project", (e) => {
			const data = JSON.parse(e.data);
			if (data.id === editor.store.get().doc?.project.id && typeof data.revision === "number") editor.actions.refresh(data.revision, data.look);
		});
		source.addEventListener("job", (e) => editor.actions.track(JSON.parse(e.data)));
		return () => source.close();
	}, [editor]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(EditorContext.Provider, {
		value: editor,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "reel",
			style,
			children: project ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Workspace, { onProject }) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ProjectList, { onProject })
		})
	});
}
function Workspace({ onProject }) {
	const loaded = useEditorState((s) => !!s.shown);
	const failed = useEditorState((s) => !s.shown && s.message?.tone === "error" ? s.message.text : null);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "reel-workspace",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Toolbar, { onProject }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "reel-middle",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Viewer, {}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Inspector, {})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Timeline, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(StatusBar, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Sounds, {}),
			!loaded && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "reel-loading",
				"aria-live": "polite",
				children: failed ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "reel-error",
					children: failed === "Not found." ? "This project is not there any more." : failed
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					icon: "list",
					tip: "All projects",
					onClick: () => onProject(null),
					children: "All projects"
				})] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "reel-spinner" }), " Opening the project…"] })
			})
		]
	});
}
var Editor_module_default = { page: "editor_page" };
// ../extensions/editor/page/EditorPage.tsx
/** ComfyShelf's colours, as CSS variables: the editor follows light and dark with the rest of the page. */
var THEME = {
	background: "var(--mantine-color-body)",
	surface: "var(--mantine-color-default)",
	raised: "var(--mantine-color-default-hover)",
	border: "var(--mantine-color-default-border)",
	text: "var(--mantine-color-text)",
	dim: "var(--mantine-color-dimmed)",
	accent: "var(--mantine-primary-color-filled)",
	accentText: "var(--mantine-primary-color-contrast)",
	danger: "var(--mantine-color-red-filled)",
	font: "var(--mantine-font-family)",
	radius: "var(--mantine-radius-sm)"
};
function EditorPage({ item, turn, rename }) {
	const host = (0, import__given_react.useMemo)(() => ({
		api: API,
		pickMedia,
		picks: ["video", "picture"],
		onExported: () => (0, import__given_comfyshelf.toast)("The video was exported. It is in the gallery."),
		onFrameSaved: () => (0, import__given_comfyshelf.toast)("The frame was saved. It is in the gallery.")
	}), []);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: Editor_module_default.page,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(VideoEditor, {
			host,
			project: item || null,
			onProject: (id) => turn(id ?? ""),
			onName: rename,
			theme: THEME
		})
	});
}
export { EditorPage as default };
