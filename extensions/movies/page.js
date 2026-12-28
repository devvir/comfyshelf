// Built from page/ (npm run extensions in web/). Change that, not this.
document.head.appendChild(Object.assign(document.createElement('style'), { textContent: ".movies_space{flex:1}.movies_title{width:260px}.movies_own{color:var(--cs-muted);border-bottom:1px solid #1e232c;flex:none;align-items:center;gap:12px;min-width:0;padding:8px 16px;display:flex}.movies_status{color:var(--cs-muted);white-space:nowrap;text-overflow:ellipsis;min-width:0;font-size:13px;overflow:hidden}.movies_fits{height:100%;container-type:size}.movies_page{grid-template-columns:minmax(300px, 360px) minmax(280px, var(--story)) 6px minmax(0, 1fr);height:100%;display:grid}.movies_page[data-alone]{grid-template-columns:minmax(300px,360px) minmax(0,1fr)}.movies_side{flex-direction:column;gap:22px;min-width:0;padding:14px 16px 20px;display:flex;overflow:auto}.movies_part{min-width:0}.movies_story{flex-direction:column;min-width:0;min-height:0;padding:14px 16px 14px 8px;display:flex}.movies_tale{flex:1;min-height:160px}.movies_tale>div,.movies_tale textarea{height:100%}.movies_tale textarea{resize:none;padding:14px 18px;font-family:inherit;font-size:15px;line-height:1.65}.movies_peek{flex-direction:column;flex:0 45%;min-height:200px;margin-top:10px;display:flex}.movies_peek>:last-child{flex:1;min-height:0}.movies_whole .movies_peek,.movies_scene .movies_peek{flex:none;height:200px;margin:0}.movies_right{min-width:0;padding:14px 16px 40px;overflow:auto}.movies_head{align-items:baseline;gap:10px;margin-bottom:8px;font-size:13px;display:flex}.movies_head h3{margin:0;font-size:15px;font-weight:600}.movies_cast{flex-direction:column;gap:6px;margin:0 0 8px;padding:0;list-style:none;display:flex}.movies_member{grid-template-columns:56px minmax(0,1fr) minmax(64px,92px) 26px 26px;align-items:center;gap:6px;display:grid}.movies_face{border:1px solid var(--cs-line);width:56px;height:56px;color:var(--cs-muted);border-radius:8px;flex:none;place-items:center;display:grid;overflow:hidden}.movies_face:hover{border-color:var(--cs-acc)}.movies_face img{object-fit:cover;width:100%;height:100%}.movies_called,.movies_what{min-width:0}.movies_member [data-on]{color:var(--cs-acc)}.movies_absent{color:var(--cs-muted);grid-column:2/-1;margin-top:-4px}.movies_cut{grid-template-columns:minmax(0,1fr) 260px;align-items:start;gap:18px;display:grid}.movies_cutPicture{text-align:center;min-width:0}.movies_cutRows{flex-direction:column;align-items:flex-start;gap:8px;display:flex}.movies_cutRow{border:1px solid var(--cs-line);border-radius:8px;grid-template-columns:minmax(0,1fr) 84px 26px;align-items:center;gap:6px;width:100%;padding:8px;display:grid}.movies_cutRow[data-active]{border-color:var(--cs-acc)}.movies_cutRow small{grid-column:1/-1}@media (width<=48em){.movies_cut{grid-template-columns:minmax(0,1fr)}}.movies_write{margin-top:8px}.movies_look{flex-direction:column;gap:6px;margin-top:16px;font-size:13px;display:flex}.movies_look>span{font-size:15px;font-weight:600}.movies_scenes{flex-direction:column;gap:10px;margin:0 0 10px;padding:0;list-style:none;display:flex}.movies_scene{border:1px solid var(--cs-line);background:#ffffff04;border-radius:10px;padding:8px 10px 10px}.movies_scene[data-busy]{opacity:.6}.movies_bar{flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:6px;font-size:13px;display:flex}.movies_who{color:var(--cs-muted);align-items:center;gap:4px;display:flex}.movies_who img{object-fit:cover;border-radius:50%;width:22px;height:22px}.movies_told{align-items:flex-start;gap:10px;display:flex}.movies_video{flex:none;width:132px}.movies_video img{object-fit:cover;border-radius:6px;width:100%;max-height:150px;display:block}.movies_video[data-old]{opacity:.45}.movies_words{flex-direction:column;flex:1;gap:6px;min-width:0;display:flex}.movies_shot{align-items:flex-start;gap:6px;display:flex}.movies_text{flex-direction:column;flex:1;align-items:flex-start;gap:4px;min-width:0;display:flex}.movies_text>:first-child{width:100%}.movies_after{flex-wrap:wrap;align-items:center;gap:10px;display:flex}.movies_reading{background:var(--cs-line);border-radius:6px;margin:10px 0 0;padding:8px 10px}.movies_seed{color:var(--cs-muted);align-items:center;gap:6px;font-size:12px;display:flex}.movies_texts{box-sizing:border-box;height:100%;padding:10px 0 4px}.movies_foot{border-top:1px solid #222832;align-items:center;gap:10px;padding:10px 22px;display:flex}.movies_asks{min-width:0}.movies_which{gap:8px;margin-bottom:8px;display:flex}.movies_record{grid-template-columns:240px minmax(0,1fr);gap:18px;display:grid}.movies_record nav{flex-direction:column;gap:2px;max-height:70vh;display:flex;overflow-y:auto}.movies_record nav button{color:inherit;font:inherit;text-align:left;cursor:pointer;background:0 0;border:0;border-radius:7px;flex-wrap:wrap;align-items:center;gap:2px 8px;padding:7px 10px;font-size:13px;display:flex}.movies_record nav button:hover{background:#1b212b}.movies_record nav button[aria-current]{background:#232a35}.movies_record nav small{width:100%;color:var(--cs-muted);text-overflow:ellipsis;white-space:nowrap;overflow:hidden}.movies_list{grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;display:grid}.movies_movie{border:1px solid var(--cs-line);border-radius:10px;position:relative;overflow:hidden}.movies_movie:hover{border-color:var(--cs-acc)}.movies_open{text-align:left;width:100%;display:block}.movies_still{aspect-ratio:16/9;object-fit:cover;background:var(--cs-line);width:100%;display:block}.movies_name{text-overflow:ellipsis;white-space:nowrap;padding:8px 10px 0;font-weight:600;display:block;overflow:hidden}.movies_says{color:var(--cs-muted);padding:2px 44px 10px 10px;font-size:13px;display:block}.movies_drop{gap:2px;display:flex;position:absolute;bottom:6px;right:6px}@container (width<=82rem){.movies_page{grid-template-rows:auto minmax(0,1fr);grid-template-columns:minmax(280px,38%) minmax(0,1fr)}.movies_page[data-alone]{grid-template-rows:minmax(0,1fr)}.movies_page:not([data-alone]) .movies_side{grid-column:1;max-height:46cqh}.movies_page:not([data-alone]) .movies_story{grid-area:2/1;padding-left:16px}.movies_divider{display:none}.movies_right{grid-area:1/2/3}}@container (width<=52rem){.movies_page,.movies_page[data-alone]{display:block;overflow:auto}.movies_side,.movies_right{overflow:visible;max-height:none!important}.movies_story{padding-left:16px}.movies_tale textarea{min-height:45vh}}@media (width<=48em){.movies_title{flex:100px;width:130px}.movies_own{flex-wrap:wrap;gap:6px;padding:6px 8px}.movies_status{display:none}.movies_video{width:76px}}.movies_whole{flex-direction:column;gap:8px;margin-bottom:10px;display:flex}.movies_ask{flex-wrap:wrap;align-items:center;gap:6px;display:flex}.movies_wish{flex:180px;min-width:120px}.movies_asked{align-items:center;gap:8px;margin-bottom:6px;font-size:13px;display:flex}.movies_found{border:1px solid var(--cs-line);border-radius:10px;padding:8px 10px;font-size:13px}.movies_found ul{flex-direction:column;gap:6px;margin:0;padding:0;list-style:none;display:flex}.movies_found li{align-items:flex-start;gap:6px;display:flex}.movies_found li>span{flex:1;min-width:0}.movies_firstPicture{align-items:center;gap:2px;display:inline-flex}.movies_firstPicture img{border-radius:4px;height:34px;display:block}.movies_versions{flex-direction:column;gap:6px;margin:10px 0 0;padding:0;font-size:13px;list-style:none;display:flex}.movies_versions li{align-items:center;gap:10px;display:flex}.movies_why{flex:1;min-width:0}.movies_people{flex-direction:column;gap:10px;margin:12px 0 0;padding:0;list-style:none;display:flex}.movies_people li{align-items:center;gap:14px;display:flex}.movies_people img{object-fit:cover;border-radius:8px;width:96px;height:96px}@media (width<=48em){.movies_record{grid-template-columns:minmax(0,1fr)}.movies_record nav{max-height:180px}}\n/*$vite$:1*/" }));
// \0rolldown/runtime.js
var __commonJSMin = (cb, mod) => () => (mod || (cb((mod = { exports: {} }).exports, mod, mod.exports), cb = null), mod.exports);
// \0given:comfyshelf.cjs
var require__given_comfyshelf = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.app;
}));
// \0given:react.cjs
var require__given_react = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.React;
}));
// ../extensions/movies/page/kinds.ts
var import__given_comfyshelf = require__given_comfyshelf();
var import__given_react = require__given_react();
var KINDS = {
	person: {
		title: "Cast",
		hint: "Who is in the story: people and animals, by the names the story gives them.",
		one: "Person",
		nobody: "somebody",
		what: [
			"woman",
			"man",
			"girl",
			"boy",
			"person",
			"dog",
			"cat"
		],
		asked: "Who is in the picture?",
		add: "Add to the cast"
	},
	place: {
		title: "Places",
		hint: "Where the story happens. A place with a picture looks the same in every scene.",
		one: "Place",
		nobody: "a place",
		what: [
			"room",
			"kitchen",
			"hallway",
			"cafe",
			"street",
			"house",
			"garden",
			"beach"
		],
		asked: "Which place is in the picture?",
		add: "Add to the places"
	},
	thing: {
		title: "Things",
		hint: "What must look the same in every scene: a car, a letter, a ring.",
		one: "Thing",
		nobody: "a thing",
		what: [
			"car",
			"bicycle",
			"letter",
			"ring",
			"bag",
			"object"
		],
		asked: "What is in the picture?",
		add: "Add to the things"
	}
};
var ALL = [
	"person",
	"place",
	"thing"
];
// ../extensions/movies/page/draft.ts
var made$1 = 0;
var key = () => `new-${++made$1}`;
/** What somebody or something can be, offered as the word is typed. */
var newShot = (text = "") => ({
	text,
	seconds: null,
	fixed: false
});
var newScene = (place = "") => ({
	key: key(),
	place,
	about: "",
	around: "",
	seconds: null,
	still: null,
	own: null,
	shots: [newShot()]
});
var newMember = (x = {}) => ({
	kind: "person",
	name: "",
	also: [],
	what: "",
	look: "",
	voice: "",
	picture: null,
	cut: "",
	box: null,
	...x
});
var shotOf = ({ lasts: _l, ...x }) => x;
/** The server's movie as it is written on. had: the draft there was, whose names for the scenes stay (what is being typed in
*  one keeps its focus). */
function draftOf(m, had) {
	const keys = new Map(had?.scenes.flatMap((s) => s.id != null ? [[s.id, s.key]] : []));
	return {
		title: m.title,
		story: m.story,
		look: m.look,
		language: m.language,
		path: m.path,
		settings: m.settings,
		music: m.music,
		keep: m.keep,
		longest: m.longest,
		brief: m.brief,
		official: m.official,
		cast: m.cast,
		scenes: m.scenes.map((s) => ({
			key: keys.get(s.id) ?? `scene-${s.id}`,
			id: s.id,
			place: s.place,
			about: s.about,
			around: s.around,
			seconds: s.planned,
			still: s.still,
			own: s.own,
			seed: s.seed,
			shots: s.shots.map(shotOf)
		}))
	};
}
/** As it is sent. Somebody without a name yet is not sent: nothing in the script can be them. */
var sent = (d) => ({
	...d,
	scenes: d.scenes.map(({ key: _k, id, ...x }) => ({
		id: id ?? null,
		...x
	})),
	cast: d.cast.map(({ thumb: _t, file: _f, ...x }) => x)
});
var same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
/** One thing both may have changed since base: this page's when it did, else the server's. */
var three = (base, mine, theirs) => same(mine, base) ? theirs : mine;
/** What was changed here and what was changed on the server (a scene written by a language model, another tab), both since
*  base, as one script. The same words changed on both sides: this page's, which somebody is typing. */
function merged(base, mine, theirs) {
	const out = { ...theirs };
	for (const k of [
		"title",
		"story",
		"look",
		"language",
		"path",
		"settings",
		"music",
		"keep",
		"longest",
		"official"
	]) Object.assign(out, { [k]: three(base[k], mine[k], theirs[k]) });
	out.brief = Object.fromEntries(Object.keys(theirs.brief).map((k) => [k, three(base.brief[k], mine.brief[k], theirs.brief[k])]));
	out.cast = castOf(base.cast, mine.cast, theirs.cast);
	out.scenes = scenesOf(base.scenes, mine.scenes, theirs.scenes);
	return out;
}
/** By their names: what each side said of somebody, and those new there after those here. */
function castOf(base, mine, theirs) {
	const by = (l, n) => l.find((x) => x.name === n), known = new Set([...mine, ...base].map((x) => x.name));
	return [...mine.flatMap((m) => {
		const b = by(base, m.name), t = by(theirs, m.name);
		if (!b) return [m];
		if (!t) return same({
			...m,
			thumb: 0,
			file: 0
		}, {
			...b,
			thumb: 0,
			file: 0
		}) ? [] : [m];
		return [{
			kind: three(b.kind, m.kind, t.kind),
			name: m.name,
			also: three(b.also, m.also, t.also),
			what: three(b.what, m.what, t.what),
			look: three(b.look, m.look, t.look),
			voice: three(b.voice, m.voice, t.voice),
			cut: three(b.cut, m.cut, t.cut),
			...same([b.picture, b.box], [m.picture, m.box]) ? {
				picture: t.picture,
				box: t.box,
				thumb: t.thumb,
				file: t.file
			} : {
				picture: m.picture,
				box: m.box,
				thumb: m.thumb,
				file: m.file
			}
		}];
	}), ...theirs.filter((x) => !known.has(x.name))];
}
function scenesOf(base, mine, theirs) {
	const was = new Map(base.map((s) => [s.id, s])), there = new Map(theirs.map((s) => [s.id, s]));
	const one = (m) => {
		const b = m.id != null ? was.get(m.id) : void 0, t = m.id != null ? there.get(m.id) : void 0;
		if (!b) return [m];
		if (!t) return same({
			...m,
			key: ""
		}, {
			...b,
			key: ""
		}) ? [] : [{
			...m,
			id: void 0
		}];
		return [{
			key: m.key,
			id: m.id,
			place: three(b.place, m.place, t.place),
			about: three(b.about, m.about, t.about),
			around: three(b.around, m.around, t.around),
			seconds: three(b.seconds, m.seconds, t.seconds),
			still: three(b.still, m.still, t.still),
			own: three(b.own, m.own, t.own),
			seed: three(b.seed, m.seed, t.seed),
			shots: three(b.shots, m.shots, t.shots)
		}];
	};
	const out = mine.flatMap(one), here = new Set(mine.map((s) => s.id));
	if (same(mine.map((s) => s.id), base.map((s) => s.id))) out.sort((a, b) => theirs.findIndex((s) => s.id === a.id) - theirs.findIndex((s) => s.id === b.id));
	theirs.forEach((t, i) => {
		if (here.has(t.id) || was.has(t.id)) return;
		const before = theirs.slice(0, i).findLast((x) => out.some((y) => y.id === x.id)), at = before ? out.findIndex((y) => y.id === before.id) + 1 : 0;
		out.splice(at, 0, t);
	});
	return out;
}
/** The scenes given the ids they were saved under, in the order they were sent. */
function identified(now, keys, saved) {
	const ids = new Map(keys.map((k, i) => [k, saved.scenes[i]?.id]));
	return now.scenes.some((s) => s.id == null && ids.get(s.key) != null) ? {
		...now,
		scenes: now.scenes.map((s) => s.id == null && ids.get(s.key) != null ? {
			...s,
			id: ids.get(s.key)
		} : s)
	} : now;
}
/** A scene too long to be made in one go, as scenes that fit, cut between its shots. lasts: how long each shot is; longest: how
*  long a scene may be. */
function divided(s, lasts, longest) {
	const out = [{
		...s,
		shots: []
	}];
	let at = 0;
	s.shots.forEach((x, i) => {
		if (at && at + lasts[i] > longest) {
			out.push({
				...newScene(s.place),
				shots: []
			});
			at = 0;
		}
		out.at(-1).shots.push(x);
		at += lasts[i];
	});
	return out;
}
/** A name of the cast changed: where the script says the old one it says the new one. Not in what is said aloud. */
function renamed(d, was, now) {
	if (!was.trim() || !now.trim() || was === now) return d;
	const find = new RegExp(`("[^"]*"|“[^”]*”|«[^»]*»)|(?<![\\p{L}\\p{N}_])${was.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\p{L}\\p{N}_])`, "gu");
	const put = (t) => t.replace(find, (_m, quoted) => quoted ?? now);
	return {
		...d,
		look: put(d.look),
		story: put(d.story),
		scenes: d.scenes.map((s) => ({
			...s,
			place: put(s.place),
			shots: s.shots.map((x) => ({
				...x,
				text: put(x.text)
			}))
		}))
	};
}
/** The cast, the places or the things with what was taken from pictures (Cut.tsx): one of them as it is now, the others
*  added as that kind. One left without a name gets one of its own: Person 3, Place 2. */
function taken(d, all, kind = "person") {
	let next = d;
	for (const t of all) {
		const look = {
			picture: t.picture.id,
			box: t.box,
			thumb: faceOf(t.picture, t.box),
			file: t.picture.file
		};
		const was = t.at != null ? next.cast[t.at] : void 0;
		if (was) {
			const name = t.name || was.name;
			next = {
				...renamed(next, was.name, name),
				cast: next.cast.map((m, i) => i === t.at ? {
					...m,
					...look,
					name,
					what: t.what
				} : m)
			};
		} else {
			const one = KINDS[kind].one;
			let n = next.cast.filter((m) => m.kind === kind).length + 1;
			while (next.cast.some((m) => m.name === `${one} ${n}`)) n++;
			next = {
				...next,
				cast: [...next.cast, newMember({
					...look,
					kind,
					name: t.name || `${one} ${n}`,
					what: t.what || (t.name || kind !== "person" ? "" : "person")
				})]
			};
		}
	}
	return next;
}
/** How a part of a picture is shown, before the server has said it. */
var faceOf = (p, box) => box ? `/api/x/movies/faces/${p.id}?box=${box.join(",")}` : p.thumb;
// ../extensions/movies/page/movies.ts
var ROOT = "/api/x/movies";
var CHANGED = "x.movies.changed";
var listPath = `${ROOT}/movies`;
/** Movies keeps pictures of its own (a place drawn for a movie, a picture of somebody of a cast): they are not the gallery's. */
var OWN = {
	id: "movies",
	label: "Movies"
};
var moviePath = (id) => `${listPath}/${id}`;
var useMovies = () => (0, import__given_comfyshelf.useServer)(listPath, [CHANGED]);
var useWriters = () => (0, import__given_comfyshelf.useServer)(`${ROOT}/writers`, [
	"download.ended",
	"engine.back",
	"engine.nodes"
]);
var choicesPath = `${ROOT}/choices`;
var templatesPath = `${ROOT}/templates`;
var defaultsPath = `${ROOT}/defaults`;
var useChoices = () => (0, import__given_comfyshelf.useServer)(choicesPath, ["texts.changed"]).data;
/** The video model a movie is made with, and the way (its steps). */
function makerOf(all, path) {
	for (const m of all?.makers ?? []) for (const w of m.ways) if (w.path === path) return {
		maker: m,
		way: w
	};
}
/** The first of a model's ways that has all it needs here. */
var readyWay = async (m) => await (0, import__given_comfyshelf.firstReady)(m.ways, (w) => ({ template: w.path }));
/** A movie begun with these pictures as its cast. */
async function begin(pictures = []) {
	const { makers } = await (0, import__given_comfyshelf.call)("GET", choicesPath), way = await (0, import__given_comfyshelf.firstReady)(makers.flatMap((m) => m.ways), (w) => ({ template: w.path }));
	const m = await (0, import__given_comfyshelf.call)("POST", listPath, {
		pictures: pictures.map((p) => p.id),
		path: way?.path ?? ""
	});
	(0, import__given_comfyshelf.setServer)(moviePath(m.id), m);
	return m;
}
/** Another movie written as this one is, with nothing made yet. */
async function copyOf(id) {
	const m = await (0, import__given_comfyshelf.call)("POST", `${moviePath(id)}/copy`);
	(0, import__given_comfyshelf.setServer)(moviePath(m.id), m);
	return m;
}
var beginWith = (pictures) => void begin(pictures).then((m) => (0, import__given_comfyshelf.openWork)("movies", String(m.id), nameOf(m))).catch(import__given_comfyshelf.toastError);
/** A scene's video: in the side panel, or in a window once it is a part of the movie. */
var showVideo = (v) => v.artifact ? (0, import__given_comfyshelf.openArtifact)(v.id) : import__given_comfyshelf.panel.open(v.id);
var nameOf = (m) => m.title || "Untitled movie";
var useVideos = (0, import__given_comfyshelf.createStore)(() => ({
	of: {},
	open: /* @__PURE__ */ new Set()
}));
var asking;
var readVideos = () => {
	clearTimeout(asking);
	asking = setTimeout(() => void (0, import__given_comfyshelf.call)("GET", `${ROOT}/videos`).then(({ of, open }) => {
		useVideos.setState({
			of,
			open: new Set(open)
		});
		(0, import__given_comfyshelf.standsChanged)();
	}).catch(() => {}), 300);
};
(0, import__given_comfyshelf.onEvent)([CHANGED, "stream.back"], readVideos);
readVideos();
var WAIT = 500;
/** One movie: the server's (its videos, what the model reads...), and the script as it is being written here, saved a
*  moment after each change. Changed elsewhere (another tab, a language model writing a scene): shown as it is now, with
*  what was changed here meanwhile (draft.merged). */
function useMovie(id) {
	const { data, error } = (0, import__given_comfyshelf.useServer)(moviePath(id), [CHANGED, "texts.changed"]);
	const [draft, setDraft] = (0, import__given_react.useState)(null), [failed, setFailed] = (0, import__given_react.useState)(null);
	const now = (0, import__given_react.useRef)(null), base = (0, import__given_react.useRef)(null), rev = (0, import__given_react.useRef)(-1), dirty = (0, import__given_react.useRef)(false), saving = (0, import__given_react.useRef)(null), timer = (0, import__given_react.useRef)(void 0);
	const show = (0, import__given_react.useCallback)((d) => {
		now.current = d;
		setDraft(d);
	}, []);
	/** The server's script, with what was changed here since the one it was changed from. */
	const take = (0, import__given_react.useCallback)((m) => {
		if (m.rev <= rev.current) return;
		const theirs = draftOf(m, now.current), mine = now.current;
		rev.current = m.rev;
		show(mine && base.current && dirty.current ? merged(base.current, mine, theirs) : theirs);
		base.current = theirs;
	}, [show]);
	const latest = (0, import__given_react.useRef)(void 0);
	latest.current = data;
	(0, import__given_react.useEffect)(() => {
		if (data && !saving.current) take(data);
	}, [data, take]);
	/** What the server answered: every view's from now on, unless something newer has come meanwhile. */
	const answered = (0, import__given_react.useCallback)((m) => (0, import__given_comfyshelf.setServer)(moviePath(id), (now) => now && now.rev > m.rev ? now : m), [id]);
	/** What was changed here, on the server. False: it could not be saved. */
	const save = (0, import__given_react.useCallback)(async () => {
		clearTimeout(timer.current);
		if (saving.current) await saving.current;
		if (!dirty.current || !now.current) return true;
		const d = now.current, keys = d.scenes.map((s) => s.key);
		dirty.current = false;
		const doing = (async () => {
			try {
				const m = await (0, import__given_comfyshelf.call)("PUT", moviePath(id), {
					...sent(d),
					rev: rev.current
				});
				rev.current = m.rev;
				if (now.current) show(identified(now.current, keys, m));
				base.current = draftOf(m, now.current);
				answered(m);
				setFailed(null);
				return true;
			} catch (e) {
				if ((0, import__given_comfyshelf.statusOf)(e) === 409) {
					dirty.current = true;
					const m = await (0, import__given_comfyshelf.call)("GET", moviePath(id));
					take(m);
					answered(m);
					return true;
				}
				dirty.current = true;
				setFailed(e.message);
				return false;
			}
		})();
		saving.current = doing;
		const ok = await doing;
		saving.current = null;
		if (latest.current) take(latest.current);
		if (dirty.current && ok) timer.current = setTimeout(() => void save(), WAIT);
		return ok;
	}, [
		id,
		show,
		take,
		answered
	]);
	const change = (0, import__given_react.useCallback)((f) => {
		if (!now.current) return;
		show(typeof f === "function" ? f(now.current) : {
			...now.current,
			...f
		});
		dirty.current = true;
		clearTimeout(timer.current);
		timer.current = setTimeout(() => void save(), WAIT);
	}, [save, show]);
	(0, import__given_react.useEffect)(() => () => {
		save();
	}, [save]);
	(0, import__given_react.useEffect)(() => {
		const last = () => {
			if (!dirty.current || !now.current || saving.current) return;
			dirty.current = false;
			fetch(moviePath(id), {
				method: "PUT",
				keepalive: true,
				headers: { "content-type": "application/json" },
				body: JSON.stringify({
					...sent(now.current),
					rev: rev.current
				})
			});
		};
		addEventListener("pagehide", last);
		return () => removeEventListener("pagehide", last);
	}, [id]);
	/** Asked of the movie once what is written is saved. Its answer is the movie. */
	const ask = (0, import__given_react.useCallback)(async (method, what, body, movie = (r) => r) => {
		try {
			do
				if (!await save()) return null;
			while (dirty.current);
			const r = await (0, import__given_comfyshelf.call)(method, `${moviePath(id)}/${what}`, body);
			answered(movie(r));
			return r;
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
			return null;
		}
	}, [
		id,
		save,
		answered
	]);
	return {
		movie: data,
		error,
		draft,
		change,
		ask,
		direct: (0, import__given_react.useCallback)((what, more = {}) => ask("POST", "direct", {
			what,
			model: chosenWriter(),
			...more
		}), [ask]),
		stop: (0, import__given_react.useCallback)(() => void ask("DELETE", "direct"), [ask]),
		failed
	};
}
var KEPT$1 = "comfyshelf.movies.writer";
var chosenWriter = () => {
	try {
		return localStorage.getItem(KEPT$1);
	} catch {
		return null;
	}
};
var chooseWriter = (file) => {
	try {
		localStorage.setItem(KEPT$1, file);
	} catch {}
};
/** What is being written: the whole of it (the plan, a change...), or a scene. */
var wholeAsk = (asks) => asks?.find((a) => a.scene == null);
var sceneAsk = (asks, scene) => scene == null ? void 0 : asks?.find((a) => a.scene === scene);
var Movie_module_default = {
	space: "movies_space",
	title: "movies_title",
	own: "movies_own",
	status: "movies_status",
	fits: "movies_fits",
	page: "movies_page",
	side: "movies_side",
	part: "movies_part",
	story: "movies_story",
	tale: "movies_tale",
	peek: "movies_peek",
	whole: "movies_whole",
	scene: "movies_scene",
	right: "movies_right",
	head: "movies_head",
	cast: "movies_cast",
	member: "movies_member",
	face: "movies_face",
	called: "movies_called",
	what: "movies_what",
	absent: "movies_absent",
	cut: "movies_cut",
	cutPicture: "movies_cutPicture",
	cutRows: "movies_cutRows",
	cutRow: "movies_cutRow",
	write: "movies_write",
	look: "movies_look",
	scenes: "movies_scenes",
	bar: "movies_bar",
	who: "movies_who",
	told: "movies_told",
	video: "movies_video",
	words: "movies_words",
	shot: "movies_shot",
	text: "movies_text",
	after: "movies_after",
	reading: "movies_reading",
	seed: "movies_seed",
	texts: "movies_texts",
	foot: "movies_foot",
	asks: "movies_asks",
	which: "movies_which",
	record: "movies_record",
	list: "movies_list",
	movie: "movies_movie",
	open: "movies_open",
	still: "movies_still",
	name: "movies_name",
	says: "movies_says",
	drop: "movies_drop",
	divider: "movies_divider",
	ask: "movies_ask",
	wish: "movies_wish",
	asked: "movies_asked",
	found: "movies_found",
	firstPicture: "movies_firstPicture",
	versions: "movies_versions",
	why: "movies_why",
	people: "movies_people"
};
// ../extensions/movies/page/Asked.tsx
var import_jsx_runtime = (/* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.jsx;
})))();
var NAMES = {
	movie: "Write the movie",
	plan: "Only the scenes",
	shots: "Write the shots",
	scene: "Write a scene",
	change: "Change",
	review: "Look it over",
	idea: "Make up a story"
};
var when$1 = (t) => (/* @__PURE__ */ new Date(t * 1e3)).toLocaleString(void 0, {
	dateStyle: "medium",
	timeStyle: "short"
});
function Whole$1({ said }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: Movie_module_default.asks,
		children: [
			said.answer !== void 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.SectionTitle, {
					as: "h4",
					children: "Answer"
				}),
				said.error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, {
					tone: "error",
					children: said.error
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextBlock, {
					maxHeight: 360,
					children: said.answer || "Nothing yet"
				})
			] }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.SectionTitle, {
				as: "h4",
				children: "Instructions"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextBlock, {
				maxHeight: 360,
				children: said.instructions || "Not kept"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.SectionTitle, {
				as: "h4",
				children: "Given with them"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextBlock, {
				maxHeight: 360,
				children: said.text || "Nothing"
			})
		]
	});
}
/** What would be sent, before it is. */
function AskingButton({ w }) {
	const [open, setOpen] = (0, import__given_react.useState)(false), [what, setWhat] = (0, import__given_react.useState)("plan"), [scene, setScene] = (0, import__given_react.useState)(null), [said, setSaid] = (0, import__given_react.useState)(), [why, setWhy] = (0, import__given_react.useState)();
	const scenes = w.movie?.scenes ?? [], at = scene ?? scenes[0]?.id ?? null, id = w.movie.id, rev = w.movie.rev;
	(0, import__given_react.useEffect)(() => {
		if (!open) return;
		let here = true;
		(0, import__given_comfyshelf.call)("POST", `${moviePath(id)}/asking`, {
			what,
			model: chosenWriter(),
			scene: what === "scene" ? at : null,
			wish: what === "change" ? "(what you ask for)" : ""
		}).then((x) => {
			if (here) {
				setSaid(x);
				setWhy(void 0);
			}
		}, (e) => {
			if (here) {
				setSaid(void 0);
				setWhy((0, import__given_comfyshelf.errorText)(e));
			}
		});
		return () => {
			here = false;
		};
	}, [
		open,
		what,
		at,
		id,
		rev
	]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
		size: "compact-sm",
		title: "What the language model would be told now",
		onClick: () => setOpen(true),
		children: "Preview..."
	}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
		opened: open,
		onClose: () => setOpen(false),
		title: "What would be asked",
		size: 860,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.DialogBody, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: Movie_module_default.which,
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
				size: "xs",
				w: 200,
				data: [
					"plan",
					"scene",
					"change",
					"review",
					"idea"
				].map((x) => ({
					value: x,
					label: x === "plan" ? NAMES.movie : NAMES[x]
				})),
				value: what,
				onChange: (x) => setWhat(x),
				"aria-label": "What is asked"
			}), what === "scene" && scenes.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
				size: "xs",
				w: 130,
				data: scenes.map((x, i) => ({
					value: String(x.id),
					label: `Scene ${i + 1}`
				})),
				value: String(at),
				onChange: (x) => setScene(Number(x)),
				"aria-label": "Scene"
			})]
		}), why ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, {
			tone: "error",
			children: why
		}) : said && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Whole$1, { said })] })
	})] });
}
/** What was sent, and what came back. */
function AskedButton({ movie, children }) {
	const [open, setOpen] = (0, import__given_react.useState)(false), [all, setAll] = (0, import__given_react.useState)(), [at, setAt] = (0, import__given_react.useState)(null), [said, setSaid] = (0, import__given_react.useState)(), now = at ?? all?.[0]?.id ?? null;
	(0, import__given_react.useEffect)(() => {
		if (open) (0, import__given_comfyshelf.call)("GET", `${moviePath(movie.id)}/asked`).then(setAll).catch(import__given_comfyshelf.toastError);
	}, [
		open,
		movie.id,
		movie.rev
	]);
	(0, import__given_react.useEffect)(() => {
		if (!open || now == null) return;
		let here = true;
		(0, import__given_comfyshelf.call)("GET", `${moviePath(movie.id)}/asked/${now}`).then((x) => {
			if (here) setSaid(x);
		}, import__given_comfyshelf.toastError);
		return () => {
			here = false;
		};
	}, [
		open,
		now,
		movie.id,
		movie.rev
	]);
	const nth = (id) => id == null ? "" : ` ${movie.scenes.findIndex((x) => x.id === id) + 1 || ""}`;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [children ? children(() => setOpen(true)) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
		size: "compact-sm",
		title: "What the language model was told, and its answers",
		onClick: () => setOpen(true),
		children: "What was asked..."
	}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
		opened: open,
		onClose: () => setOpen(false),
		title: "What was asked",
		size: 1020,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.DialogBody, { children: [all && !all.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "Nothing was asked of a language model for this movie yet." }), !!all?.length && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: Movie_module_default.record,
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("nav", {
				"aria-label": "What was asked",
				children: all.map((x) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
					type: "button",
					"aria-current": x.id === now ? "true" : void 0,
					onClick: () => setAt(x.id),
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("b", { children: x.what === "scene" ? `Scene${nth(x.scene)}` : NAMES[x.what] }),
						x.state === "failed" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Tag, {
							tone: "warn",
							children: "Failed"
						}),
						x.state === "waiting" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Tag, {
							tone: "info",
							children: "Being written"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("small", { children: [
							when$1(x.at),
							" · ",
							x.model
						] }),
						x.wish && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("small", { children: x.wish })
					]
				}, x.id))
			}), said && said.id === now && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Whole$1, { said })]
		})] })
	})] });
}
// ../extensions/movies/page/Preset.tsx
var CUSTOM = "custom";
/** none: what it says with nothing chosen. text, onText: the words of Custom. lines: they take more than one line. */
function Preset({ label, options, value, onChange, text, onText, none, placeholder, lines, size = "xs", inside }) {
	const groups = [...new Set(options.map((o) => o.group ?? ""))], own = value === CUSTOM, items = (g) => options.filter((o) => (o.group ?? "") === g).map((o) => ({
		value: o.id,
		label: o.label
	}));
	const words = {
		size,
		value: text,
		onChange: onText,
		placeholder,
		"aria-label": `${label}, in your own words`
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		style: {
			display: "flex",
			flexDirection: "column",
			gap: 6,
			minWidth: 0
		},
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
			size,
			auto: none,
			value,
			onChange,
			"aria-label": label,
			searchable: options.length > 12,
			comboboxProps: inside ? { withinPortal: false } : void 0,
			data: [{
				value: CUSTOM,
				label: "Custom"
			}, ...groups.flatMap((g) => g ? [{
				group: g,
				items: items(g)
			}] : items(g))],
			renderOption: ({ option }) => {
				const tip = options.find((o) => o.id === option.value)?.tip;
				return tip ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					style: { display: "block" },
					children: option.label
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("small", {
					style: { color: "var(--cs-muted)" },
					children: tip
				})] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: option.label });
			}
		}), own && (lines ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
			...words,
			minRows: 2,
			maxRows: 8
		}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, { ...words }))]
	});
}
// ../extensions/movies/page/Settings.tsx
var SHAPES = [
	{
		id: "wide",
		label: "Wide, 16:9"
	},
	{
		id: "tall",
		label: "Tall, 9:16"
	},
	{
		id: "square",
		label: "Square"
	},
	{
		id: "classic",
		label: "Classic, 4:3"
	},
	{
		id: "cinema",
		label: "Cinema, 21:9"
	}
];
var PACES = [
	{
		id: "calm",
		label: "Calm",
		tip: "Few cuts, long shots"
	},
	{
		id: "normal",
		label: "Normal"
	},
	{
		id: "fast",
		label: "Fast",
		tip: "Many cuts, short shots"
	},
	{
		id: "take",
		label: "No cuts",
		tip: "The camera moves instead: people and places stay the same"
	}
];
var FREEDOM = [
	{
		value: "",
		label: "Fill in what is missing"
	},
	{
		value: "close",
		label: "As few as possible"
	},
	{
		value: "free",
		label: "Improve it freely"
	}
];
var HELP = [
	{
		value: "",
		label: "Automatic"
	},
	{
		value: "full",
		label: "Detailed notes"
	},
	{
		value: "light",
		label: "Name of the type only"
	}
];
var SPOKEN = [
	"English",
	"Spanish",
	"French",
	"German",
	"Italian",
	"Portuguese",
	"Chinese",
	"Japanese",
	"Korean",
	"Russian",
	"Arabic",
	"Hindi"
];
var STARTS = [
	{
		from: "refs",
		label: "From the cast's pictures",
		tip: "Makes the scenes with somebody or some place that has a picture. Only templates that take several pictures and make scenes are listed."
	},
	{
		from: "words",
		label: "From text",
		tip: "Makes the scenes where nobody has a picture."
	},
	{
		from: "still",
		label: "From a first picture",
		tip: "Makes the scenes given a first picture."
	}
];
function Video({ value: v, change, all, movie }) {
	const now = makerOf(all, v.path), b = v.brief, set = (x) => change({ brief: {
		...b,
		...x
	} }), most = Math.min(60, now?.maker.most ?? 60);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.FormGrid, { children: [
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Model",
			tip: "The video model that makes the scenes. The script is the same for all of them: each is told it the way it was taught.",
			hint: now?.maker.tip ?? "The first of these models that is already downloaded.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
				data: all?.makers.map((m) => ({
					value: m.id,
					label: m.label
				})) ?? [],
				value: now?.maker.id ?? null,
				auto: movie ? void 0 : "Automatic",
				"aria-label": "Model",
				onChange: async (id) => {
					const m = all?.makers.find((x) => x.id === id);
					if (m) change({
						path: (await readyWay(m)).path,
						settings: {},
						longest: Math.min(v.longest, m.most),
						brief: {
							...b,
							templates: {}
						}
					});
					else change({
						path: "",
						settings: {}
					});
				}
			})
		}),
		!!now && now.maker.ways.length > 1 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Version",
			tip: "A faster one to try the movie with, or the full one. Changing it makes every scene again.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
				data: now.maker.ways.map((x) => ({
					value: x.path,
					label: x.label
				})),
				value: now.way.path,
				onChange: (path) => change({
					path,
					settings: {}
				}),
				"aria-label": "Version"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Shape",
			tip: "How wide the picture is for its height. Custom: two numbers, such as 3:2. A scene that starts from a picture has the picture's shape.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Preset, {
				label: "Shape",
				size: "sm",
				none: "Default of the model",
				options: SHAPES,
				value: b.shape,
				onChange: (shape) => set({ shape }),
				text: b.shape_text,
				onText: (shape_text) => set({ shape_text }),
				placeholder: "3:2"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Longest scene",
			tip: "How long a scene may be. A longer scene keeps its people, place and voices together for longer, but takes more memory, and may be longer than the model was made for.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.NumberField, {
				kind: "int",
				min: Math.min(5, most),
				max: most,
				suffix: " s",
				value: Math.min(v.longest, most),
				onChange: (x) => typeof x === "number" && x >= Math.min(5, most) && change({ longest: Math.min(most, x) }),
				"aria-label": "Longest scene"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Rules for every scene",
			tip: "Added to the prompt of every scene, to keep the video model from its usual mistakes, such as people who walk backwards. Say what should happen, not what should not: MiniMax H3 has no negative prompt. Leave it empty to add nothing.",
			action: b.rules != null && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
				size: "compact-xs",
				onClick: () => set({ rules: null }),
				children: "Reset"
			}),
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
				minRows: 2,
				maxRows: 8,
				value: b.rules ?? all?.rules ?? "",
				onChange: (rules) => set({ rules }),
				"aria-label": "Rules for every scene"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Background music",
			tip: "Lets the video model add music to each scene. The music changes from one scene to the next. Leave it off to add one track over the whole movie in the video editor.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Toggle, {
				checked: v.music,
				onChange: (music) => change({ music }),
				label: "Background music"
			})
		}),
		now?.maker.official && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Structured prompts",
			tip: `Writes the prompt of each scene in the format ${now.maker.label} was trained with: who is in each picture, each shot with its time, then the sounds. Off: each scene is described in plain sentences.`,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Toggle, {
				checked: v.official,
				onChange: (official) => change({ official }),
				label: "Structured prompts"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			full: true,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.SectionTitle, { children: "Joined movie" })
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Scenes in the gallery",
			tip: "Off: once the movie is finished, its scenes are kept with it as artifacts and leave the gallery. On: they stay in the gallery too.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Toggle, {
				checked: b.scenes === "gallery",
				onChange: (on) => set({ scenes: on ? "gallery" : "" }),
				label: "Scenes in the gallery"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Movie tags",
			tip: "Given to the movie when it is joined for the first time. Empty: none. A movie joined again keeps the tags and stars the one before had.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TagsField, {
				value: b.movie_tags,
				onChange: (movie_tags) => set({ movie_tags }),
				"aria-label": "Movie tags"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Scene tags",
			tip: "Given to the video of each scene as it arrives in the gallery. Empty: none. Videos already there keep the tags they have.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TagsField, {
				value: b.scene_tags,
				onChange: (scene_tags) => set({ scene_tags }),
				"aria-label": "Scene tags"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.KeepOriginal, {
			value: v.keep,
			onChange: (keep) => change({ keep }),
			label: "Keep earlier versions",
			tip: "When scenes change and the movie is joined again, the one before stays in the gallery. Off: it goes to the trash."
		})
	] });
}
/** The templates the scenes are made with: the model's own, or any other, and what each has to set. */
function Templates({ value: v, change, all, movie, w, leave }) {
	const { data } = (0, import__given_comfyshelf.useServer)(templatesPath, ["engine.nodes"]), now = makerOf(all, v.path), own = v.brief.templates;
	const pick = (from, path) => {
		const { [from]: _, ...rest } = own;
		change({ brief: {
			...v.brief,
			templates: path ? {
				...rest,
				[from]: path
			} : rest
		} });
	};
	const list = (from) => {
		const t = data?.[from] ?? [], entry = (x) => ({
			value: x.path,
			label: x.title
		});
		return [{
			group: "Yours",
			items: t.filter((x) => x.mine).map(entry)
		}, {
			group: "ComfyShelf",
			items: t.filter((x) => !x.mine).map(entry)
		}].filter((g) => g.items.length);
	};
	const title = (from, path) => data?.[from].find((x) => x.path === path)?.title;
	const cast = w?.draft?.cast.flatMap((m) => m.picture != null && m.thumb ? [m.picture] : []) ?? [], refs = own.refs ?? now?.way.refs, pictures = refs ? cast : [], path = pictures.length ? refs : own.words ?? now?.way.words ?? "";
	const form = (0, import__given_comfyshelf.useTemplate)(path, path ? pictures[0] ?? 0 : null, v.settings), changed = JSON.stringify(form.changed), longest = Math.max(5, ...movie?.scenes.map((x) => x.seconds) ?? []);
	(0, import__given_react.useEffect)(() => {
		if (changed !== JSON.stringify(v.settings) && form.data) change({ settings: JSON.parse(changed) });
	}, [changed]);
	if (!now) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "Choose a video model first. Its templates are shown here." });
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.FormGrid, { children: [
		STARTS.map(({ from, label, tip }) => {
			const its = now.way[from], used = own[from] ?? its;
			return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
				label,
				tip,
				action: used && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					size: "compact-xs",
					onClick: () => {
						leave();
						(0, import__given_comfyshelf.openTemplate)(used, { whole: true });
					},
					children: "Open in canvas"
				}),
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
					data: list(from),
					auto: its ? `${title(from, its) ?? now.maker.label} (default)` : "None",
					value: own[from] ?? "",
					onChange: (x) => pick(from, x),
					searchable: true,
					"aria-label": label
				})
			}, from);
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			full: true,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "To change one, open it in the canvas and save it as a template. Yours are then listed here. A template needs a box with a setting named Prompt, and one named Seconds to be as long as its scene." })
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			full: true,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.SectionTitle, { children: "Settings of the template" })
		}),
		path ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TemplateSettings, {
			form,
			without: ["Prompt", "Seconds"]
		}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			full: true,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: movie ? "They are shown once somebody in the cast has a picture." : "They depend on the pictures of each movie, and are in its own settings." })
		}),
		path && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			full: true,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TemplateMemory, {
				form,
				path,
				pictures: pictures.slice(0, 2),
				values: { Seconds: longest }
			})
		})
	] });
}
function Written$1({ value: v, change, w, movie, leave }) {
	const b = v.brief, set = (x) => change({ brief: {
		...b,
		...x
	} }), { data: writers } = useWriters(), [chosen, setChosen] = (0, import__given_react.useState)(chosenWriter), here = writers?.filter((x) => x.here) ?? [];
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.FormGrid, { children: [
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Language model",
			tip: "The model that writes. Larger ones follow long instructions better. Those of a language model server, such as Ollama, are listed too. A cloud model answers without waiting for a card, and your story is sent to that service.",
			action: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
				size: "compact-xs",
				onClick: () => {
					leave();
					(0, import__given_comfyshelf.openSettings)("ComfyUI");
				},
				children: "Model settings..."
			}),
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
				data: here.map((x) => ({
					value: x.file,
					label: x.label
				})),
				value: (here.find((x) => x.file === chosen) ?? here.find((x) => !x.cloud))?.file ?? null,
				onChange: (x) => {
					setChosen(x);
					chooseWriter(x);
				},
				placeholder: "None is installed",
				"aria-label": "Language model"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Pace",
			tip: "How often it cuts. Custom: say it in your own words.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Preset, {
				label: "Pace",
				size: "sm",
				none: "Default of the type",
				options: PACES,
				value: b.pace,
				onChange: (pace) => set({ pace }),
				text: b.pace_text,
				onText: (pace_text) => set({ pace_text }),
				placeholder: "Slow at first, frantic by the end"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Changes to the story",
			tip: "How much the language model may add to your story. A film shows things a story leaves out, such as how somebody gets there or what they say when they fall.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
				data: FREEDOM.slice(1),
				auto: FREEDOM[0].label,
				value: b.freedom,
				onChange: (freedom) => set({ freedom }),
				"aria-label": "Changes to the story"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Language of the dialogue",
			tip: "The language people speak in the movie. Leave it empty to use the language of the story.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Suggest, {
				value: b.speech,
				data: SPOKEN,
				onChange: (speech) => set({ speech }),
				placeholder: "Same as the story",
				"aria-label": "Language of the dialogue"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Language of the script",
			tip: "The language the shots are described in. Video models follow English best. The dialogue is not affected.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
				data: [{
					value: "en",
					label: "English"
				}, {
					value: "story",
					label: "Same as the story"
				}],
				value: v.language,
				onChange: (language) => change({ language }),
				"aria-label": "Language of the script"
			})
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Notes on the type",
			tip: "What the language model is told about the type of movie, such as how a horror film builds tension. A small model writes better with detailed notes. A large one already knows, and writes better without. Automatic: detailed notes for models under 20 billion parameters.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
				data: HELP.slice(1),
				auto: HELP[0].label,
				value: b.help,
				onChange: (help) => set({ help }),
				"aria-label": "Notes on the type"
			})
		}),
		w && movie && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			full: true,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
				gap: "xs",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AskingButton, { w }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AskedButton, { movie })]
			})
		})
	] });
}
var WRITER = [
	"movies.writer",
	"movies.choices",
	"movies.models",
	"movies.kinds"
];
var WORDING = [
	"movies.said",
	"movies.gestures",
	"movies.camera",
	"movies.styles",
	"movies.forms"
];
/** One window for both. */
function All({ title, reach, opened, onClose, foot, ...x }) {
	const [page, setPage] = (0, import__given_react.useState)("video");
	const own = x.movie && {
		label: "This movie",
		all: "Every movie",
		values: x.value.brief.texts,
		onChange: (texts) => x.change({ brief: {
			...x.value.brief,
			texts
		} }),
		says: {
			own: "A change here is for this movie only. Reset puts back what every movie uses.",
			all: "A change here is for every movie you have and every new one. A movie with a text of its own keeps that text."
		}
	};
	const shared = x.movie ? void 0 : "These texts are shared by every movie you have and every new one. A movie can have texts of its own, in its own settings.";
	const pages = [
		{
			key: "video",
			label: "Video",
			icon: "video",
			content: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Video, { ...x })
		},
		{
			key: "templates",
			label: "Templates",
			icon: "canvas",
			content: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Templates, {
				...x,
				leave: onClose
			})
		},
		{
			key: "writing",
			label: "Writing",
			icon: "edit",
			content: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Written$1, {
				...x,
				leave: onClose
			})
		},
		{
			key: "instructions",
			label: "Instructions",
			icon: "log",
			content: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: Movie_module_default.texts,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextsEditor, {
					of: "movies",
					sets: WRITER,
					own,
					note: shared,
					tools: x.w && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AskingButton, { w: x.w })
				})
			})
		},
		{
			key: "wording",
			label: "Prompt wording",
			icon: "palette",
			content: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: Movie_module_default.texts,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextsEditor, {
					of: "movies",
					sets: WORDING,
					own,
					note: shared
				})
			})
		}
	];
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Dialog, {
		opened,
		onClose,
		title,
		subtitle: reach,
		size: 1080,
		flush: true,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.SidebarLayout, {
			pages: pages.map((p) => ({
				...p,
				content: opened && p.key === page ? p.content : null
			})),
			value: page,
			onChange: setPage
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: Movie_module_default.foot,
			children: [
				foot,
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					tone: "primary",
					onClick: onClose,
					children: "Done"
				})
			]
		})]
	});
}
function Settings({ w, movie, opened, onClose }) {
	const d = w.draft, value = {
		look: d.look,
		language: d.language,
		path: d.path,
		settings: d.settings,
		music: d.music,
		keep: d.keep,
		longest: d.longest,
		official: d.official,
		brief: d.brief
	};
	const keep = async () => {
		if (!await (0, import__given_comfyshelf.ask)({
			title: "Start new movies with these settings?",
			action: "Use for new movies",
			message: "New movies will start with the video model, the templates and the writing settings of this movie. What this movie is after, its length and its own instructions stay with this movie. Movies you already have do not change."
		})) return;
		const said = {
			...value,
			look: "",
			brief: {
				...value.brief,
				tone: "",
				seconds: null,
				texts: {}
			}
		};
		try {
			(0, import__given_comfyshelf.setServer)(defaultsPath, await (0, import__given_comfyshelf.call)("PUT", defaultsPath, said));
			(0, import__given_comfyshelf.toast)("New movies start with these settings.");
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(All, {
		title: "Movie settings",
		reach: `Only ${d.title.trim() || "this movie"} changes`,
		opened,
		onClose,
		value,
		change: w.change,
		all: useChoices(),
		w,
		movie,
		foot: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			size: "compact-sm",
			title: "New movies start with the video model, the templates and the writing settings of this movie",
			onClick: () => void keep(),
			children: "Use for new movies..."
		})
	});
}
var useOpen = (0, import__given_comfyshelf.createStore)(() => ({ open: false }));
var openDefaults = () => useOpen.setState({ open: true });
var closeDefaults = () => useOpen.setState({ open: false });
function DefaultSettings() {
	const { open } = useOpen(), all = useChoices(), { data } = (0, import__given_comfyshelf.useServer)(open ? defaultsPath : null, ["x.movies.changed"]), [edits, setEdits] = (0, import__given_react.useState)({});
	const value = data && {
		...data,
		...edits
	};
	const save = async (next) => {
		try {
			(0, import__given_comfyshelf.setServer)(defaultsPath, await (0, import__given_comfyshelf.call)("PUT", defaultsPath, next));
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		}
	};
	(0, import__given_react.useEffect)(() => {
		if (!value || !Object.keys(edits).length) return;
		const t = setTimeout(() => void save(value).then(() => setEdits({})), 500);
		return () => clearTimeout(t);
	}, [edits]);
	const close = () => {
		if (value && Object.keys(edits).length) save(value).then(() => setEdits({}));
		closeDefaults();
	};
	const reset = async () => {
		if (!await (0, import__given_comfyshelf.ask)({
			title: "Reset the settings for new movies?",
			message: "New movies will start with the settings ComfyShelf came with. Movies you already have stay as they are.",
			action: "Reset"
		})) return;
		try {
			(0, import__given_comfyshelf.setServer)(defaultsPath, await (0, import__given_comfyshelf.call)("DELETE", defaultsPath));
			setEdits({});
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		}
	};
	if (!value) return null;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(All, {
		title: "Settings for new movies",
		reach: "Movies you already have do not change",
		opened: open,
		onClose: close,
		value,
		change: (x) => setEdits((e) => ({
			...e,
			...x
		})),
		all,
		foot: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			size: "compact-sm",
			disabled: !data?.own,
			onClick: () => void reset(),
			children: "Reset"
		})
	});
}
// ../extensions/movies/page/Bar.tsx
/** home: goes to the list (none: this is the list). open: shows a movie just begun. */
function Bar({ home, open }) {
	const { data } = useMovies();
	const start = async () => {
		try {
			const m = await begin();
			open(m.id, nameOf(m));
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			size: "compact-sm",
			disabled: !home,
			onClick: home,
			children: "All movies"
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Text, {
			size: "sm",
			c: "dimmed",
			children: data ? (0, import__given_comfyshelf.plural)(data.length, "movie") : "Loading…"
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			size: "compact-sm",
			title: "What new movies start with",
			onClick: openDefaults,
			children: "Settings for new movies..."
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			size: "compact-sm",
			title: "What the language model and the video model are told",
			onClick: () => (0, import__given_comfyshelf.openTexts)("movies"),
			children: "Instructions..."
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			size: "compact-sm",
			tone: "primary",
			onClick: start,
			children: "New movie"
		})
	] });
}
// ../extensions/movies/page/Home.tsx
async function drop(m) {
	if (!await (0, import__given_comfyshelf.ask)({
		title: `Delete ${nameOf(m)}?`,
		message: "The script will be deleted. The movie and its scenes stay in the gallery.",
		action: "Delete",
		danger: true
	})) return;
	try {
		await (0, import__given_comfyshelf.call)("DELETE", moviePath(m.id));
	} catch (e) {
		(0, import__given_comfyshelf.toastError)(e);
	}
}
function Home({ open }) {
	const { data } = useMovies();
	const copy = async (m) => {
		try {
			const made = await copyOf(m.id);
			open(made.id, nameOf(made));
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.TabView, {
		keep: "movies",
		tools: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Bar, { open }),
		children: [data && !data.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "Write a story, say who is in it, and it is made scene by scene and joined." }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: Movie_module_default.list,
			children: data?.map((m) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Movie_module_default.movie,
				"data-movie": m.id,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Clickable, {
					className: Movie_module_default.open,
					onClick: () => open(m.id, nameOf(m)),
					"aria-label": `Open ${nameOf(m)}`,
					children: [
						m.thumb ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
							className: Movie_module_default.still,
							src: m.thumb,
							alt: "",
							loading: "lazy"
						}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.still }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: Movie_module_default.name,
							children: nameOf(m)
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: Movie_module_default.says,
							children: !m.scenes ? "No scenes yet" : m.done === m.scenes ? (0, import__given_comfyshelf.plural)(m.scenes, "scene") : `${m.done} of ${(0, import__given_comfyshelf.plural)(m.scenes, "scene")} made`
						})
					]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
					className: Movie_module_default.drop,
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "copy",
						label: `Copy ${nameOf(m)}`,
						tip: "A new movie that starts as this one",
						size: 28,
						iconSize: 16,
						onClick: () => copy(m)
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "trash",
						label: `Delete ${nameOf(m)}`,
						size: 28,
						iconSize: 16,
						onClick: () => void drop(m)
					})]
				})]
			}, m.id))
		})]
	});
}
// ../extensions/movies/page/Brief.tsx
var LENGTHS = [
	15,
	30,
	60,
	120,
	180,
	300
];
var long = (n) => n < 60 ? `${n} seconds` : n === 60 ? "1 minute" : `${n / 60} minutes`;
/** How long the movie is to be: as its story needs, about so long, or any length. */
function Length({ value, onChange }) {
	const [own, setOwn] = (0, import__given_react.useState)(false), custom = own || value != null && !LENGTHS.includes(value);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		style: {
			display: "flex",
			gap: 6
		},
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
			size: "xs",
			style: { flex: 1 },
			auto: "As the story needs",
			value: custom ? CUSTOM : value == null ? "" : String(value),
			"aria-label": "Length",
			data: [{
				value: CUSTOM,
				label: "Custom"
			}, ...LENGTHS.map((n) => ({
				value: String(n),
				label: `About ${long(n)}`
			}))],
			onChange: (v) => {
				setOwn(v === CUSTOM);
				if (v !== "custom") onChange(v ? Number(v) : null);
				else onChange(value ?? 45);
			}
		}), custom && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.NumberField, {
			size: "xs",
			kind: "int",
			w: 92,
			min: 1,
			max: 1800,
			suffix: " s",
			value: value ?? "",
			onChange: (v) => typeof v === "number" && v > 0 && onChange(v),
			"aria-label": "Length in seconds"
		})]
	});
}
function Brief({ w, onMore }) {
	const { draft, change, movie } = w, b = draft.brief, all = useChoices();
	const set = (x) => change((d) => ({
		...d,
		brief: {
			...d.brief,
			...x
		}
	}));
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: Movie_module_default.part,
		"data-brief": true,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
				className: Movie_module_default.head,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: "Movie" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-xs",
						onClick: onMore,
						children: "More..."
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.FormGrid, { children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
					label: "Type",
					tip: "What kind of movie it is. The language model that writes it knows what a comedy or a horror film asks for: how people talk, what is heard, how it is filmed. Custom: say it in your own words.",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Preset, {
						label: "Type",
						none: "Any",
						options: all?.kinds ?? [],
						value: b.kind,
						onChange: (kind) => set({ kind }),
						text: b.kind_text,
						onText: (kind_text) => set({ kind_text }),
						placeholder: "A comedic sitcom in the style of the nineties",
						lines: true
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
					label: "Look",
					tip: "How the picture looks. It is said in every scene, so they match. Custom: say it in your own words.",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Preset, {
						label: "Look",
						none: "Not set",
						options: all?.styles ?? [],
						value: b.style,
						onChange: (style) => set({ style }),
						text: b.style_text,
						onText: (style_text) => set({ style_text }),
						placeholder: "Oil painting, thick brush strokes",
						lines: true
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
					label: "Length",
					tip: "About how long the movie is to be. A story too short for it gets more moments, and a long one is told in fewer.",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Length, {
						value: b.seconds,
						onChange: (seconds) => set({ seconds })
					})
				})
			] }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
				className: Movie_module_default.look,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "What you are after" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
					minRows: 2,
					maxRows: 8,
					value: b.tone,
					onChange: (tone) => set({ tone }),
					placeholder: "Light and silly, until the last scene.",
					"aria-label": "What you are after"
				})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
				className: Movie_module_default.look,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "In every scene" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
						minRows: 2,
						maxRows: 8,
						value: draft.look,
						onChange: (v) => change({ look: v }),
						placeholder: "It is raining. Everybody wears winter coats.",
						"aria-label": "In every scene"
					}),
					!!movie?.every && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Hint, { children: ["Also in every scene: ", movie.every] })
				]
			})
		]
	});
}
// ../extensions/movies/page/Cut.tsx
var made = 0;
var row = (x = {}) => ({
	key: `r${++made}`,
	at: null,
	name: "",
	what: "",
	box: null,
	...x
});
function Cut({ pictures, member, kind, onDone, onClose }) {
	const [all, setAll] = (0, import__given_react.useState)(() => pictures.map((picture, i) => ({
		picture,
		rows: [row(i === 0 && member ? member : {})]
	})));
	const [k, setK] = (0, import__given_react.useState)(0), [active, setActive] = (0, import__given_react.useState)(null);
	const { picture, rows } = all[k], last = k === all.length - 1, of = KINDS[kind], named = (r, i) => r.name.trim() || `${of.one} ${i + 1}`;
	const setRows = (f) => setAll((was) => was.map((x, i) => i === k ? {
		...x,
		rows: f(x.rows)
	} : x));
	const set = (key, x) => setRows((was) => was.map((r) => r.key === key ? {
		...r,
		...x
	} : r));
	const draw = (box) => {
		const free = rows.find((r) => !r.box);
		if (free) {
			set(free.key, { box });
			setActive(free.key);
		} else {
			const more = row({ box });
			setRows((was) => [...was, more]);
			setActive(more.key);
		}
	};
	const other = async () => {
		const [c] = await (0, import__given_comfyshelf.pick)({
			title: "Choose another picture",
			kind: "images",
			own: OWN,
			many: false
		});
		if (c) setAll((was) => was.map((x, i) => i === k ? {
			picture: {
				id: c.id,
				thumb: c.thumb,
				file: c.file
			},
			rows: x.rows.map((r) => ({
				...r,
				box: null
			}))
		} : x));
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
		opened: true,
		onClose,
		size: 980,
		title: member?.name ? `Picture of ${member.name}` : of.asked,
		subtitle: all.length > 1 ? `${k + 1} of ${all.length}` : void 0,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.DialogBody, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: Movie_module_default.cut,
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Movie_module_default.cutPicture,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.BoxPicker, {
					src: picture.file,
					alt: "The picture",
					active,
					onActive: setActive,
					onChange: (key, box) => set(key, { box }),
					onDraw: draw,
					onRemove: (key) => set(key, { box: null }),
					boxes: rows.flatMap((r, i) => r.box ? [{
						key: r.key,
						box: r.box,
						label: named(r, i)
					}] : [])
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "Drag around one person to use only that part." })]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Movie_module_default.cutRows,
				children: [rows.map((r, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: Movie_module_default.cutRow,
					"data-taken": true,
					"data-active": r.key === active || void 0,
					onFocus: () => setActive(r.key),
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, {
							size: "xs",
							value: r.name,
							onChange: (v) => set(r.key, { name: v }),
							placeholder: named(r, i),
							"aria-label": `Name ${i + 1}`,
							"data-autofocus": !i && !member || void 0
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Suggest, {
							size: "xs",
							data: of.what,
							value: r.what,
							onChange: (v) => set(r.key, { what: v }),
							placeholder: of.what[0],
							"aria-label": `What ${named(r, i)} is`
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "trash",
							label: `Leave out ${named(r, i)}`,
							size: 26,
							iconSize: 15,
							disabled: rows.length < 2 || r.at != null,
							onClick: () => setRows((was) => was.filter((x) => x.key !== r.key))
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("small", {
							className: "muted",
							children: r.box ? "Part of the picture" : "Whole picture"
						})
					]
				}, r.key)), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					size: "compact-sm",
					onClick: () => setRows((was) => [...was, row()]),
					children: "Add somebody"
				})]
			})]
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
			justify: "space-between",
			mt: "md",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
				onClick: () => void other(),
				children: "Choose another picture..."
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
				gap: "xs",
				children: [k > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					onClick: () => setK(k - 1),
					children: "Back"
				}), last ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					tone: "primary",
					onClick: () => onDone(all.flatMap((x) => x.rows.map((r) => ({
						at: r.at,
						name: r.name.trim(),
						what: r.what.trim(),
						box: r.box,
						picture: x.picture
					})))),
					children: member ? "Done" : of.add
				}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					tone: "primary",
					onClick: () => setK(k + 1),
					children: "Next"
				})]
			})]
		})] })
	});
}
// ../extensions/movies/page/Members.tsx
function Members({ w, kind, there }) {
	const { draft, change } = w, [open, setOpen] = (0, import__given_react.useState)(null), cast = draft.cast, of = KINDS[kind];
	const set = (i, x) => change((d) => ({
		...d,
		cast: d.cast.map((m, k) => k === i ? {
			...m,
			...x
		} : m)
	}));
	const [cutting, setCutting] = (0, import__given_react.useState)(null);
	const pictureOf = (c) => ({
		id: c.id,
		thumb: c.thumb,
		file: c.file
	});
	const picture = async (i) => {
		const m = cast[i];
		if (m.picture != null && m.file) return setCutting({
			at: i,
			pictures: [{
				id: m.picture,
				thumb: m.box ? null : m.thumb ?? null,
				file: m.file
			}]
		});
		const [c] = await (0, import__given_comfyshelf.pick)({
			title: `Choose a picture of ${m.name || of.nobody}`,
			kind: "images",
			own: OWN,
			many: false
		});
		if (c) setCutting({
			at: i,
			pictures: [pictureOf(c)]
		});
	};
	const add = async () => {
		const cards = await (0, import__given_comfyshelf.pick)({
			title: of.add,
			kind: "images",
			own: OWN,
			many: true
		});
		if (cards.length) setCutting({ pictures: cards.map(pictureOf) });
	};
	const twice = (m) => !!m.name.trim() && cast.filter((x) => x.name.trim() === m.name.trim()).length > 1;
	const shown = open != null ? cast[open] : void 0;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: Movie_module_default.part,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
				className: Movie_module_default.head,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: of.title }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-xs",
						"aria-label": of.add,
						onClick: (e) => (0, import__given_comfyshelf.showMenuAt)(e.currentTarget, [
							{
								label: "From pictures...",
								run: () => void add()
							},
							{
								label: "Create a picture...",
								title: "Drawn from your words, and kept with the pictures of Movies",
								run: () => (0, import__given_comfyshelf.makeOwnPicture)(OWN)
							},
							{
								label: "Without a picture",
								run: () => change((d) => ({
									...d,
									cast: [...d.cast, newMember({ kind })]
								}))
							}
						]),
						children: "Add..."
					})
				]
			}),
			!cast.some((m) => m.kind === kind) && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: of.hint }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
				className: Movie_module_default.cast,
				children: cast.map((m, i) => m.kind !== kind ? null : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
					className: Movie_module_default.member,
					"data-member": m.name,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Clickable, {
							className: Movie_module_default.face,
							title: m.picture != null ? "Cut out or change the picture" : "Choose a picture",
							"aria-label": `Picture of ${m.name || of.nobody}`,
							onClick: () => void picture(i),
							children: m.thumb ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
								src: m.thumb,
								alt: ""
							}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Icon, {
								name: m.picture != null ? "warn" : "plus",
								size: 18
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(NameField, {
							value: m.name,
							bad: twice(m),
							onCommit: (v) => change((d) => {
								return {
									...renamed(d, d.cast[i].name, v),
									cast: d.cast.map((x, k) => k === i ? {
										...x,
										name: v
									} : x)
								};
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Suggest, {
							size: "xs",
							className: Movie_module_default.what,
							data: of.what,
							value: m.what,
							onChange: (v) => set(i, { what: v }),
							placeholder: of.what[0],
							"aria-label": `What ${m.name || "it"} is`
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "settings",
							label: `${kind === "person" ? "Look and voice" : "Look"} of ${m.name || of.nobody}`,
							size: 26,
							iconSize: 15,
							"data-on": !!(m.look || m.voice || m.also.length) || void 0,
							onClick: () => setOpen(i)
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "trash",
							label: `Remove ${m.name || of.nobody}`,
							size: 26,
							iconSize: 15,
							onClick: () => change((d) => ({
								...d,
								cast: d.cast.filter((_, k) => k !== i)
							}))
						}),
						draft.scenes.length > 0 && m.name.trim() && !there.has(m.name.trim()) && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("small", {
							className: Movie_module_default.absent,
							children: "In no scene"
						})
					]
				}, i))
			}),
			cutting && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Cut, {
				kind,
				pictures: cutting.pictures,
				member: cutting.at != null ? {
					at: cutting.at,
					...cast[cutting.at]
				} : void 0,
				onClose: () => setCutting(null),
				onDone: (all) => {
					change((d) => taken(d, all, kind));
					setCutting(null);
				}
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
				opened: !!shown,
				onClose: () => setOpen(null),
				title: shown?.name || (kind === "person" ? "Look and voice" : "Look"),
				size: 520,
				children: shown && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.DialogBody, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.FormGrid, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
						label: "Other names",
						tip: kind === "person" ? "What else the story calls them, such as the waitress. Each means the same person." : "What else the story calls it. Each means the same one.",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TagsField, {
							value: shown.also,
							onChange: (v) => set(open, { also: v }),
							"aria-label": "Other names"
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
						label: "Look",
						tip: kind === "person" ? "How they look, for somebody without a picture: a tall man in a grey suit. It is said in every scene they are in. With a picture, the picture is what counts." : "How it looks, without a picture. It is said in every scene it is in. With a picture, the picture is what counts.",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
							minRows: 2,
							maxRows: 6,
							value: shown.look,
							onChange: (v) => set(open, { look: v }),
							placeholder: LOOKS[kind],
							"aria-label": "Look"
						})
					}),
					kind === "person" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
						label: "Voice",
						tip: "How they sound when they speak. It is said in every scene they speak in, so the voice changes less from one scene to the next.",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, {
							value: shown.voice,
							onChange: (v) => set(open, { voice: v }),
							placeholder: "low, a little hoarse",
							"aria-label": "Voice"
						})
					}),
					shown.picture != null && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
						label: "Background",
						tip: "What is behind somebody in their picture can turn up in the scene. Cut out: only they are taken from the picture. The cast and things are cut out unless you say otherwise. A place keeps its whole picture.",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
							auto: kind === "place" ? "Keep the whole picture" : "Cut out",
							value: shown.cut,
							onChange: (v) => set(open, { cut: v }),
							data: [{
								value: "yes",
								label: "Cut out"
							}, {
								value: "no",
								label: "Keep the whole picture"
							}],
							"aria-label": "Background"
						})
					})
				] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Group, {
					justify: "flex-end",
					mt: "md",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						tone: "primary",
						onClick: () => setOpen(null),
						children: "Done"
					})
				})] })
			})
		]
	});
}
var LOOKS = {
	person: "a tall man in a grey suit",
	place: "a narrow hallway with green tiles",
	thing: "an old red bicycle"
};
/** A name, changed everywhere once it is whole: not at each letter. */
function NameField({ value, bad, onCommit }) {
	const [typed, setTyped] = (0, import__given_react.useState)(null);
	const done = () => {
		if (typed !== null && typed.trim() !== value) onCommit(typed.trim());
		setTyped(null);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, {
		size: "xs",
		className: Movie_module_default.called,
		value: typed ?? value,
		onChange: setTyped,
		onBlur: done,
		onKeyDown: (e) => {
			if (e.key === "Enter") e.currentTarget.blur();
		},
		placeholder: "Name",
		"aria-label": "Name",
		error: bad,
		title: bad ? "Somebody else has this name" : void 0
	});
}
// ../extensions/movies/page/People.tsx
function People({ movie }) {
	const [open, setOpen] = (0, import__given_react.useState)(false), [busy, setBusy] = (0, import__given_react.useState)(null), left = movie.unknown;
	if (!left.length) return null;
	const say = async (id, said) => {
		setBusy(id);
		try {
			(0, import__given_comfyshelf.setServer)(moviePath(movie.id), await (0, import__given_comfyshelf.call)("POST", `${moviePath(movie.id)}/people/${id}`, { said }));
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		}
		setBusy(null);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Notice, {
		tone: "warn",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
			gap: 8,
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [
				"Who is in ",
				(0, import__given_comfyshelf.plural)(left.length, "picture"),
				"?"
			] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
				size: "compact-xs",
				onClick: () => setOpen(true),
				children: "Answer..."
			})]
		})
	}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
		opened: open,
		onClose: () => setOpen(false),
		title: "Who is in the pictures?",
		size: 560,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.DialogBody, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "A real person has to agree before a movie is made with them. If somebody has not agreed, take the picture out of the movie." }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
			className: Movie_module_default.people,
			children: left.map((p) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
				"data-unknown": p.id,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
					src: p.thumb,
					alt: ""
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
					gap: 6,
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						loading: busy === p.id,
						onClick: () => void say(p.id, "nobody"),
						children: "Nobody real"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						disabled: busy === p.id,
						onClick: () => void say(p.id, "agreed"),
						children: "Real, and they agreed"
					})]
				})]
			}, p.id))
		})] })
	})] });
}
// ../extensions/movies/page/Camera.tsx
var ROWS = [
	{
		of: "size",
		label: "Seen",
		tip: "How much of the people and the place is in the frame.",
		placeholder: "only her hands"
	},
	{
		of: "angle",
		label: "From",
		tip: "Where the camera stands.",
		placeholder: "from inside the fridge"
	},
	{
		of: "move",
		label: "Camera",
		tip: "How the camera moves during the shot.",
		placeholder: "the camera falls to the floor"
	},
	{
		of: "into",
		label: "Begins with",
		tip: "How the shot before turns into this one.",
		placeholder: "the screen shatters to show"
	}
];
function Camera({ shot, first, name, set }) {
	const all = useChoices()?.camera;
	const known = (of) => !shot[of] || !!all?.[of].some((t) => t.id === shot[of]);
	const says = [...ROWS.filter((r) => !(first && r.of === "into")).flatMap((r) => shot[r.of] && shot[r.of] !== "cut" ? [all?.[r.of].find((t) => t.id === shot[r.of])?.label ?? shot[r.of].trim()] : []), ...shot.sound ? ["Sound"] : []].filter(Boolean).join(" · ");
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.PopoverButton, {
		size: "compact-xs",
		width: 340,
		label: says || "Camera...",
		title: "How it is filmed",
		"aria-label": `Camera of ${name}`,
		"data-camera": says || void 0,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.FormGrid, { children: [ROWS.filter((r) => !(first && r.of === "into")).map((r) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: r.label,
			tip: r.tip,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Preset, {
				inside: true,
				label: r.label,
				none: r.of === "into" ? "Cut" : "The model's choice",
				options: (all?.[r.of] ?? []).filter((t) => t.id !== "cut"),
				value: known(r.of) ? shot[r.of] === "cut" ? "" : shot[r.of] ?? "" : CUSTOM,
				onChange: (v) => set({ [r.of]: v === "custom" ? " " : v }),
				text: known(r.of) ? "" : shot[r.of].trimStart(),
				onText: (v) => set({ [r.of]: v || " " }),
				placeholder: r.placeholder
			})
		}, r.of)), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
			label: "Sound",
			tip: "What is heard besides the voices: steps, rain, a door. Only for a video model that makes sound.",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, {
				size: "xs",
				value: shot.sound ?? "",
				onChange: (sound) => set({ sound }),
				placeholder: "cups, rain on the window",
				"aria-label": "Sound"
			})
		})] })
	});
}
// ../extensions/movies/page/History.tsx
var when = (t) => (/* @__PURE__ */ new Date(t * 1e3)).toLocaleString(void 0, {
	dateStyle: "medium",
	timeStyle: "short"
});
function History({ w, movie, opened, onClose }) {
	const [all, setAll] = (0, import__given_react.useState)();
	(0, import__given_react.useEffect)(() => {
		if (opened) (0, import__given_comfyshelf.call)("GET", `${moviePath(movie.id)}/versions`).then(setAll).catch(import__given_comfyshelf.toastError);
	}, [
		opened,
		movie.id,
		movie.rev
	]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
		opened,
		onClose,
		title: "Earlier scripts",
		size: 560,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.DialogBody, { children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "The script is kept before each change a language model makes and each time it is made. Going back keeps the script there is now too." }),
			all && !all.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "None yet." }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
				className: Movie_module_default.versions,
				children: all?.map((v) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
					"data-version": true,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: Movie_module_default.why,
							children: v.why
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "muted",
							children: [
								(0, import__given_comfyshelf.plural)(v.scenes, "scene"),
								" · ",
								when(v.at)
							]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
							size: "compact-xs",
							onClick: async () => {
								if (await w.ask("POST", "back", { version: v.id })) onClose();
							},
							children: "Go back to it"
						})
					]
				}, v.id))
			})
		] })
	});
}
// ../extensions/movies/page/Story.tsx
/** What a language model writes, as it writes it, and a way to stop it. */
function Asked({ id, onStop, says }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: Movie_module_default.peek,
		"data-asked": true,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: Movie_module_default.asked,
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("b", { children: says }),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					size: "compact-xs",
					onClick: onStop,
					children: "Stop"
				})
			]
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.WrittenSoFar, {
			id,
			fill: true
		})]
	});
}
var HERE = {
	movie: "Planning the movie",
	plan: "Planning the movie",
	idea: "Writing the story"
};
function Story({ w }) {
	const { draft, change, movie } = w, { data: writers } = useWriters(), [chosen, setChosen] = (0, import__given_react.useState)(chosenWriter);
	const here = writers?.filter((x) => x.here) ?? [], model = here.find((x) => x.file === chosen) ?? here.find((x) => !x.cloud), whole = wholeAsk(movie?.asks), mine = whole && HERE[whole.what] ? whole : void 0;
	const told = !!draft.story.trim(), free = !!model && !movie?.asks.length;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: Movie_module_default.story,
		"data-story": true,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
				className: Movie_module_default.head,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: "Story" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "muted",
						children: "Any language"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-xs",
						disabled: !free,
						title: told ? "A fuller story from this one" : "A story made up for you",
						onClick: () => void w.direct("idea"),
						children: told ? "Improve" : "Surprise me"
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
				className: Movie_module_default.tale,
				autosize: false,
				value: draft.story,
				onChange: (v) => change({ story: v }),
				"aria-label": "Story",
				placeholder: "Paula looks at George, and George pretends not to notice. John comes in and stares at them for a few seconds. \"You came,\" says Paula."
			}),
			mine && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Asked, {
				id: mine.id,
				onStop: w.stop,
				says: HERE[mine.what]
			}),
			!!movie?.note && !whole && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Notice, {
				tone: "warn",
				children: movie.note
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
				gap: 6,
				className: Movie_module_default.write,
				children: [
					here.length > 1 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
						size: "xs",
						w: 230,
						data: here.map((x) => ({
							value: x.file,
							label: x.label
						})),
						value: model?.file ?? null,
						onChange: (v) => {
							setChosen(v);
							chooseWriter(v);
						},
						"aria-label": "Language model",
						title: "The language model that writes"
					}),
					writers && !here.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Needs, { of: "movies:writing" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
					!draft.scenes.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						onClick: () => change({ scenes: [newScene()] }),
						children: "Add a scene by hand"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
						gap: 2,
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
							size: "compact-sm",
							tone: draft.scenes.length ? "default" : "primary",
							loading: !!mine && mine.what !== "idea",
							disabled: !free || !told,
							onClick: () => void w.direct("movie"),
							children: "Write the movie"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "more",
							size: 26,
							iconSize: 14,
							label: "Other ways to write",
							disabled: !free || !told,
							onClick: (e) => (0, import__given_comfyshelf.showMenuAt)(e.currentTarget, [{
								label: "Only the scenes, without shots",
								run: () => void w.direct("plan")
							}, {
								label: "The whole movie",
								run: () => void w.direct("movie")
							}])
						})]
					})
				]
			})
		]
	});
}
// ../extensions/movies/page/Scenes.tsx
var STATE = {
	adding: "Adding to the queue",
	waiting: "Waiting",
	running: "Being made",
	done: "Done",
	failed: "Failed",
	none: "Not made"
};
var blank = (x) => !x.shots.some((y) => y.text.trim());
function Scenes({ w, onAgain }) {
	const { draft, change, movie } = w, { scenes } = draft, saved = new Map(movie?.scenes.map((x) => [x.id, x]));
	const total = movie?.scenes.reduce((a, x) => a + (x.shots.some((y) => y.text.trim()) ? x.seconds : x.planned ?? 0), 0) ?? 0, wanted = draft.brief.seconds;
	const whole = wholeAsk(movie?.asks), all = !!whole && whole.what !== "review" && whole.what !== "idea";
	const order = (0, import__given_comfyshelf.useSortable)(scenes.map((x) => x.key), (keys) => change((d) => ({
		...d,
		scenes: keys.flatMap((k) => d.scenes.find((x) => x.key === k) ?? [])
	})));
	const set = (key, f) => change((d) => ({
		...d,
		scenes: d.scenes.flatMap((x) => x.key === key ? f(x) : x)
	}));
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: Movie_module_default.right,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
				className: Movie_module_default.head,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("h3", { children: [
					scenes.length || "",
					" ",
					(0, import__given_comfyshelf.counted)(scenes.length, "Scene")
				] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
					className: "muted",
					children: [total ? (0, import__given_comfyshelf.dur)(total) : "", total && wanted ? ` of about ${(0, import__given_comfyshelf.dur)(wanted)}` : ""]
				})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Whole, { w }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
				className: Movie_module_default.scenes,
				children: order.ids.map((key, i) => {
					const x = scenes.find((y) => y.key === key), ask = sceneAsk(movie?.asks, x?.id);
					return x && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Scene, {
						at: i + 1,
						x,
						was: x.id != null ? saved.get(x.id) : void 0,
						cast: draft.cast,
						longest: draft.longest,
						rows: order.row(key),
						busy: all || !!ask,
						locked: !!whole || !!ask,
						writes: ask?.id ?? null,
						onStop: w.stop,
						handle: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.SortHandle, { ...order.handle(key, `Move scene ${i + 1}`) }),
						set: (f) => set(key, f),
						onRemove: () => change((d) => ({
							...d,
							scenes: d.scenes.filter((y) => y.key !== key)
						})),
						onAgain,
						onWrite: (wish) => void w.direct("scene", {
							scene: x.id,
							wish
						})
					}, key);
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
				size: "compact-sm",
				onClick: () => change((d) => ({
					...d,
					scenes: [...d.scenes, newScene(d.scenes.at(-1)?.place)]
				})),
				children: "Add scene"
			})
		]
	});
}
/** What is asked for the whole script. */
function Whole({ w }) {
	const { draft, movie } = w, { data: writers } = useWriters(), [wish, setWish] = (0, import__given_react.useState)(""), [history, setHistory] = (0, import__given_react.useState)(false);
	const asks = movie?.asks ?? [], whole = wholeAsk(asks), free = !asks.length && !!writers?.some((x) => x.here), bare = draft.scenes.filter(blank).length, written = bare < draft.scenes.length;
	const ask = async (text) => {
		if (text.trim() && await w.direct("change", { wish: text })) setWish("");
	};
	const aside = async (at) => {
		try {
			(0, import__given_comfyshelf.setServer)(moviePath(movie.id), await (0, import__given_comfyshelf.call)("DELETE", `${moviePath(movie.id)}/review/${at}`));
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		}
	};
	const nth = (scene) => scene == null ? 0 : (movie?.scenes.findIndex((x) => x.id === scene) ?? -1) + 1, found = movie?.review;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: Movie_module_default.whole,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
				className: Movie_module_default.ask,
				onSubmit: (e) => {
					e.preventDefault();
					ask(wish);
				},
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, {
						size: "xs",
						className: Movie_module_default.wish,
						value: wish,
						onChange: setWish,
						disabled: !written,
						placeholder: "Make it funnier. Add a dog. Shorter.",
						"aria-label": "What should change"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						type: "submit",
						loading: whole?.what === "change",
						disabled: !free || !written || !wish.trim(),
						children: "Change"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						loading: whole?.what === "review",
						disabled: !free || !written,
						title: "A language model says what could be better",
						onClick: () => void w.direct("review"),
						children: "Look it over"
					}),
					bare > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						tone: "primary",
						disabled: !free,
						onClick: () => void w.direct("shots"),
						children: ["Write ", bare === draft.scenes.length ? "the shots" : `${(0, import__given_comfyshelf.plural)(bare, "scene")} more`]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "undo",
						label: "Undo",
						tip: movie?.back ? `Undo. ${movie.back}` : "Nothing to undo",
						size: 28,
						iconSize: 16,
						disabled: !movie?.back,
						onClick: () => void w.ask("POST", "back", {})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "queued",
						label: "Earlier scripts",
						size: 28,
						iconSize: 16,
						onClick: () => setHistory(true)
					}),
					movie && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AskedButton, {
						movie,
						children: (open) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "log",
							label: "What was asked",
							size: 28,
							iconSize: 16,
							onClick: open
						})
					})
				]
			}),
			whole?.what === "change" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Asked, {
				id: whole.id,
				onStop: w.stop,
				says: "Changing the script"
			}),
			whole?.what === "review" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Asked, {
				id: whole.id,
				onStop: w.stop,
				says: "Looking it over"
			}),
			found && !whole && (found.length ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Movie_module_default.found,
				"data-found": true,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: Movie_module_default.asked,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("b", { children: [(0, import__given_comfyshelf.plural)(found.length, "thing"), " to look at"] }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
							size: "compact-xs",
							disabled: !free,
							onClick: () => void w.direct("change", { wish: found.map((x) => `${x.scene != null ? `Scene ${nth(x.scene)}: ` : ""}${x.fix || x.wrong}`).join("\n") }),
							children: "Fix all"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
							size: "compact-xs",
							onClick: () => void aside(-1),
							children: "Put aside"
						})
					]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", { children: found.map((x, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [
						x.scene != null && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("b", { children: [
							"Scene ",
							nth(x.scene),
							". "
						] }),
						x.wrong,
						" ",
						x.fix && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "muted",
							children: x.fix
						})
					] }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-xs",
						disabled: x.scene != null ? !!whole || !!sceneAsk(asks, x.scene) : !free,
						"aria-label": `Fix: ${x.wrong}`,
						onClick: async () => {
							if (await (x.scene != null ? w.direct("scene", {
								scene: x.scene,
								wish: x.fix || x.wrong
							}) : w.direct("change", { wish: x.fix || x.wrong }))) await aside(i);
						},
						children: "Fix"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "close",
						label: `Put aside: ${x.wrong}`,
						size: 22,
						iconSize: 13,
						onClick: () => void aside(i)
					})
				] }, i)) })]
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: Movie_module_default.found,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: Movie_module_default.asked,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("b", { children: "Nothing to change was found." }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
							size: "compact-xs",
							onClick: () => void aside(-1),
							children: "Close"
						})
					]
				})
			})),
			movie && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(History, {
				w,
				movie,
				opened: history,
				onClose: () => setHistory(false)
			})
		]
	});
}
function Scene({ at, x, was, cast, longest, rows, handle, busy, locked, writes, onStop, set, onRemove, onAgain, onWrite }) {
	const [told, setTold] = (0, import__given_react.useState)(false), lasts = x.shots.map((_, i) => was?.shots[i]?.lasts ?? 3), long = lasts.reduce((a, b) => a + b, 0) > longest, bare = blank(x);
	const [thumb, setThumb] = (0, import__given_react.useState)(null);
	const shot = (i, v) => set((y) => ({
		...y,
		shots: y.shots.map((z, k) => k === i ? {
			...z,
			...v
		} : z)
	}));
	const state = was?.stale ? "Changed since" : busy ? "Being written" : bare ? "No shots yet" : STATE[was?.state ?? "none"];
	const fresh = was?.state === "done" && !was.stale;
	const again = async () => {
		const wish = await (0, import__given_comfyshelf.askText)({
			title: `Write scene ${at} again`,
			message: "A language model writes this scene again. Say what should change, or leave it empty for a better one.",
			action: "Write",
			input: {
				label: "What should change",
				value: "",
				multiline: true
			}
		});
		if (wish != null) onWrite(wish);
	};
	const still = async () => {
		const [c] = await (0, import__given_comfyshelf.pick)({
			title: `Choose the first picture of scene ${at}`,
			kind: "images",
			own: OWN,
			many: false
		});
		if (c) {
			setThumb({
				id: c.id,
				thumb: c.thumb
			});
			set((y) => ({
				...y,
				still: c.id
			}));
		}
	};
	const seen = x.still == null ? null : thumb?.id === x.still ? thumb.thumb : was?.still_thumb;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
		"data-scene": at,
		...rows,
		className: `${Movie_module_default.scene} ${rows.className ?? ""}`,
		"data-busy": busy || void 0,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Movie_module_default.bar,
				children: [
					handle,
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("b", { children: ["Scene ", at] }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						"data-state": true,
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Tag, {
							tone: was?.stale || was?.state === "failed" ? "warn" : was?.state === "done" ? "accent" : "info",
							title: was?.error ?? void 0,
							children: state
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "muted",
						children: was ? bare ? was.planned ? `About ${was.planned} s` : "" : `${was.seconds} s` : ""
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: Movie_module_default.who,
						children: was?.who.map((n) => {
							const m = cast.find((c) => c.name === n);
							return m?.thumb ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
								src: m.thumb,
								alt: n,
								title: n
							}, n) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("small", { children: n }, n);
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "auto",
						label: "Write again...",
						size: 28,
						iconSize: 16,
						disabled: locked || x.id == null || bare,
						onClick: () => void again()
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "scan",
						label: fresh ? "Make again" : "Make this scene",
						tip: fresh ? "Only this scene, with another seed" : "Only this scene",
						size: 28,
						iconSize: 16,
						disabled: !was || bare || locked || !!was.problem || was.state === "adding",
						onClick: () => onAgain(was.id)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "details",
						label: "What the model reads",
						size: 28,
						iconSize: 16,
						"aria-pressed": told,
						disabled: !was,
						onClick: () => setTold(!told)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "trash",
						label: `Remove scene ${at}`,
						size: 28,
						iconSize: 16,
						onClick: onRemove
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Movie_module_default.told,
				children: [was?.video && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Clickable, {
					className: Movie_module_default.video,
					"data-old": was.old || void 0,
					title: was.old ? "The video before" : "Show the video",
					"aria-label": `Scene ${at}'s video`,
					onClick: () => showVideo(was.video),
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
						src: was.video.thumb,
						alt: ""
					})
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: Movie_module_default.words,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, {
							size: "xs",
							value: x.place,
							onChange: (v) => set((y) => ({
								...y,
								place: v
							})),
							placeholder: "Place and time: the cafe, at dusk",
							"aria-label": `Place of scene ${at}`
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
							size: "xs",
							minRows: 1,
							maxRows: 6,
							value: x.about,
							onChange: (v) => set((y) => ({
								...y,
								about: v
							})),
							placeholder: "What happens",
							"aria-label": `What happens in scene ${at}`,
							title: "For the language model that writes the shots. The video model does not read it"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
							size: "xs",
							minRows: 1,
							maxRows: 6,
							value: x.around,
							onChange: (v) => set((y) => ({
								...y,
								around: v
							})),
							placeholder: "Around them: students and teachers walk past",
							"aria-label": `Around scene ${at}`,
							title: "Who and what else is there, said in every shot"
						}),
						x.shots.map((y, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: Movie_module_default.shot,
							"data-shot": i + 1,
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: Movie_module_default.text,
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
										minRows: 1,
										maxRows: 10,
										value: y.text,
										onChange: (v) => shot(i, { text: v }),
										"aria-label": `Scene ${at}, shot ${i + 1}`,
										placeholder: i ? "George looks away." : "Paula looks at George. \"You came,\" she says."
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Camera, {
										shot: y,
										first: !i,
										name: `shot ${i + 1} of scene ${at}`,
										set: (v) => shot(i, v)
									})]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.NumberField, {
									kind: "float",
									size: "xs",
									w: 74,
									min: 1,
									max: longest,
									step: .5,
									decimalScale: 1,
									suffix: " s",
									value: y.fixed ? y.seconds ?? "" : "",
									placeholder: was ? `${lasts[i]} s` : "Auto",
									"data-auto": !y.fixed || void 0,
									onChange: (v) => shot(i, typeof v === "number" && v > 0 ? {
										seconds: v,
										fixed: true
									} : {
										seconds: null,
										fixed: false
									}),
									"aria-label": `Length of shot ${i + 1} of scene ${at}`,
									title: "Empty: worked out from the words"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
									icon: "close",
									label: `Remove shot ${i + 1}`,
									size: 24,
									iconSize: 14,
									disabled: x.shots.length < 2,
									onClick: () => set((z) => ({
										...z,
										shots: z.shots.filter((_, k) => k !== i)
									}))
								})
							]
						}, i)),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: Movie_module_default.after,
							children: [
								bare && !!x.about.trim() && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
									size: "compact-xs",
									tone: "primary",
									disabled: locked || x.id == null,
									onClick: () => onWrite(""),
									children: "Write the shots"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
									size: "compact-xs",
									onClick: () => set((y) => ({
										...y,
										shots: [...y.shots, newShot()]
									})),
									children: "Add shot"
								}),
								x.still == null ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
									size: "compact-xs",
									title: "The picture this scene starts from",
									onClick: () => void still(),
									children: "First picture..."
								}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: Movie_module_default.firstPicture,
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Clickable, {
										title: "Another first picture",
										"aria-label": `First picture of scene ${at}`,
										onClick: () => void still(),
										children: seen ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
											src: seen,
											alt: ""
										}) : "First picture"
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
										icon: "close",
										label: "No first picture",
										size: 20,
										iconSize: 12,
										onClick: () => set((y) => ({
											...y,
											still: null
										}))
									})]
								}),
								!bare && was?.problem && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, {
									tone: "error",
									children: was.problem
								}),
								long && x.shots.length > 1 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
									size: "compact-xs",
									onClick: () => set((y) => divided(y, lasts, longest)),
									children: "Divide it"
								}),
								was?.state === "failed" && was.error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, {
									tone: "error",
									children: was.error
								}),
								!was?.problem && was?.advice && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: was.advice })
							]
						})
					]
				})]
			}),
			writes != null && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Asked, {
				id: writes,
				onStop,
				says: `Writing scene ${at}`
			}),
			told && was && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Movie_module_default.reading,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: Movie_module_default.asked,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("b", { children: "What the model reads" }),
						x.own != null && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Tag, {
							tone: "info",
							children: "Your words"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
							className: Movie_module_default.seed,
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								title: "The same seed and the same script make the same video",
								children: "Seed"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.NumberField, {
								kind: "int",
								size: "xs",
								w: 150,
								min: 0,
								value: x.seed ?? was.seed,
								onChange: (v) => typeof v === "number" && v >= 0 && set((y) => ({
									...y,
									seed: v
								})),
								"aria-label": `Seed of scene ${at}`
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
							size: "compact-xs",
							disabled: x.own == null,
							title: "Worked out from the script again",
							onClick: () => set((y) => ({
								...y,
								own: null
							})),
							children: "Reset"
						})
					]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
					size: "xs",
					minRows: 3,
					maxRows: 24,
					value: x.own ?? was.told,
					onChange: (v) => set((y) => ({
						...y,
						own: v
					})),
					"aria-label": `What the model reads of scene ${at}`,
					"data-reads": true
				})]
			})
		]
	});
}
// ../extensions/movies/page/MovieView.tsx
function MovieView({ id, rename, home, open }) {
	const w = useMovie(id), title = w.draft?.title;
	(0, import__given_react.useEffect)(() => {
		if (title !== void 0) rename(nameOf({ title }));
	}, [title, rename]);
	if (!w.draft || !w.movie) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TabView, {
		tools: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Bar, {
			home,
			open
		}),
		children: w.error ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, {
			tone: "error",
			children: (0, import__given_comfyshelf.errorText)(w.error)
		}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "Loading…" })
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Written, {
		w,
		movie: w.movie,
		home,
		open
	});
}
var STORY = 34;
var KEPT = "comfyshelf.movies.story";
function useStoryShare() {
	const [share, set] = (0, import__given_react.useState)(() => {
		try {
			return Number(localStorage.getItem(KEPT)) || STORY;
		} catch {
			return STORY;
		}
	});
	return [share, (v) => {
		set(v);
		try {
			localStorage.setItem(KEPT, String(v));
		} catch {}
	}];
}
function Written({ w, movie, home, open }) {
	const draft = w.draft, all = useChoices(), [settings, setSettings] = (0, import__given_react.useState)(false), [busy, setBusy] = (0, import__given_react.useState)(false);
	const { change } = w, page = (0, import__given_react.useRef)(null), [share, setShare] = useStoryShare(), split = draft.scenes.length > 0;
	(0, import__given_react.useEffect)(() => {
		if (all && !makerOf(all, draft.path)) readyWay(all.makers[0]).then((x) => change({ path: x.path }));
	}, [
		all,
		draft.path,
		change
	]);
	const n = movie.to_make, needs = [...movie.uses.map((template) => ({
		template,
		values: movie.settings
	})), ...movie.cuts ? ["movies:cutting"] : []], missing = (0, import__given_comfyshelf.useNeeds)(needs.length ? needs : null).ready === false;
	const make = async (front, again = []) => {
		setBusy(true);
		const r = await w.ask("POST", "make", {
			front,
			again
		}, (x) => x.movie);
		setBusy(false);
		if (!r) return;
		if (r.queued.sent || r.queued.adding || r.queued.failed) try {
			(0, import__given_comfyshelf.asked)(r.queued, "scene", "scene", front);
		} catch (e) {
			(0, import__given_comfyshelf.toast)((0, import__given_comfyshelf.errorText)(e));
		}
		else if (r.movie.joining) (0, import__given_comfyshelf.toast)("The scenes are being joined.");
	};
	const wrong = movie.scenes.find((x) => x.problem && (x.stale || x.state === "none" || x.state === "failed"))?.problem;
	const says = w.failed ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
		className: "bad",
		children: ["Not saved. ", w.failed]
	}) : movie.error ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
		className: "bad",
		children: movie.error
	}) : movie.joining ? "The scenes are being joined" : wrong ? wrong : !movie.scenes.length ? "" : movie.scenes.length < 2 ? "Joined from two scenes on" : n ? "" : movie.scenes.some((x) => x.state !== "done") ? "Being made" : "Made";
	const there = new Set(movie.scenes.flatMap((x) => x.who));
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.TabView, {
		flush: true,
		tools: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Bar, {
			home,
			open
		}),
		strip: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: Movie_module_default.own,
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, {
					className: Movie_module_default.title,
					size: "xs",
					value: draft.title,
					onChange: (v) => change({ title: v }),
					placeholder: "Untitled movie",
					"aria-label": "Title"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: Movie_module_default.status,
					"data-status": true,
					children: says
				}),
				needs.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Needs, { of: needs }),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
				!movie.video && !movie.joining && movie.scenes.length > 1 && movie.scenes.every((x) => x.state === "done" && !x.stale) && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					size: "compact-sm",
					title: "The joined video is no longer in the gallery",
					onClick: () => void w.ask("POST", "join", {}),
					children: "Join the scenes"
				}),
				movie.video && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					size: "compact-sm",
					onClick: () => import__given_comfyshelf.panel.open(movie.video.id),
					children: "Show the movie"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					size: "compact-sm",
					onClick: () => setSettings(true),
					children: "Settings..."
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.QueueButton, {
					label: n ? `Queue ${n}` : "Queue",
					busy,
					disabled: !n || missing || movie.asks.some((a) => a.what !== "review"),
					onQueue: (f) => void make(f)
				})
			]
		}),
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: Movie_module_default.fits,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				ref: page,
				className: Movie_module_default.page,
				"data-alone": !split || void 0,
				style: { "--story": `${share}%` },
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: Movie_module_default.side,
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(People, { movie }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Brief, {
								w,
								onMore: () => setSettings(true)
							}),
							ALL.map((kind) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Members, {
								w,
								kind,
								there
							}, kind))
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Story, { w }),
					split && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Resizer, {
						className: Movie_module_default.divider,
						label: "Resize the story",
						sign: 1,
						reset: innerWidth * STORY / 100,
						get: () => page.current?.querySelector("[data-story]")?.offsetWidth ?? 0,
						set: (px) => {
							const whole = page.current?.offsetWidth;
							if (whole) setShare(Math.max(15, Math.min(65, px / whole * 100)));
						}
					}),
					split && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Scenes, {
						w,
						onAgain: (x) => void make(false, [x])
					})
				]
			})
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Settings, {
			w,
			movie,
			opened: settings,
			onClose: () => setSettings(false)
		})]
	});
}
// ../extensions/movies/page/index.tsx
var RECENT = 8;
var start = () => void begin().then((m) => (0, import__given_comfyshelf.openWork)("movies", String(m.id), nameOf(m))).catch(import__given_comfyshelf.toastError);
/** The movies last changed, once they are read. */
var recent = async () => {
	const all = await (0, import__given_comfyshelf.call)("GET", listPath);
	return all.length ? all.slice(0, RECENT).map((m) => ({
		label: nameOf(m),
		run: () => (0, import__given_comfyshelf.openWork)("movies", String(m.id), nameOf(m))
	})) : [{ h: "None yet" }];
};
var menu = () => [
	{
		label: "New movie",
		run: start
	},
	(0, import__given_comfyshelf.reading)("movies.recent", "Open", recent()),
	{
		label: "All movies",
		run: () => (0, import__given_comfyshelf.openWork)("movies")
	},
	"-",
	{
		label: "Settings for new movies...",
		run: openDefaults
	},
	{
		label: "Instructions...",
		run: () => (0, import__given_comfyshelf.openTexts)("movies")
	},
	"-",
	{
		label: "Help",
		run: () => (0, import__given_comfyshelf.openDoc)("guide/movies")
	}
];
var windows = [{
	name: "The settings for new movies",
	View: DefaultSettings,
	order: 60,
	close: closeDefaults
}];
var apps = [{
	id: "movies",
	label: "Movies",
	icon: "theater",
	order: 20,
	menu,
	View: ({ item, turn, rename }) => /^\d+$/.test(item) ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MovieView, {
		id: Number(item),
		rename,
		home: () => turn(""),
		open: (id, title) => (0, import__given_comfyshelf.openWork)("movies", String(id), title)
	}, item) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Home, { open: (id, title) => turn(String(id), title) })
}];
var imageMenu = [{
	id: "movie",
	label: "Start a movie with it",
	order: 60,
	inside: "video",
	entry: (it, picked) => (0, import__given_comfyshelf.isPicture)(it.path) ? {
		label: "Movie...",
		title: "A story in scenes, with who is in the pictures",
		run: () => beginWith(picked.filter((c) => !c.making && !(0, import__given_comfyshelf.isVideo)(c.path)))
	} : null
}, {
	id: "its_movie",
	label: "Open its movie",
	order: 30,
	stands: (it) => useVideos.getState().open.has(it.id) ? {
		label: "A scene of a movie not finished",
		icon: "theater"
	} : null,
	entry: (it, picked) => {
		const id = picked.length > 1 && picked.includes(it) ? void 0 : useVideos.getState().of[it.id];
		return id != null ? {
			label: "Open its movie",
			run: () => (0, import__given_comfyshelf.openWork)("movies", String(id))
		} : null;
	}
}];
/** In the side panel of a movie's video: the way to its movie. */
function ItsMovie({ d }) {
	const id = useVideos((v) => v.of[d.id]);
	return id == null ? null : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
		size: "xs",
		onClick: () => (0, import__given_comfyshelf.openWork)("movies", String(id)),
		children: "Open the movie"
	});
}
var sections = [{
	id: "movie",
	title: "Movie",
	order: 6,
	when: (d) => useVideos.getState().of[d.id] != null,
	View: ItsMovie
}];
export { apps, imageMenu, sections, windows };
