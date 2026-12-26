// Built from page/ (npm run extensions in web/). Change that, not this.
document.head.appendChild(Object.assign(document.createElement('style'), { textContent: ".movies_space{flex:1}.movies_title{width:260px}.movies_status{color:var(--cs-muted);white-space:nowrap;text-overflow:ellipsis;min-width:0;font-size:13px;overflow:hidden}.movies_fits{height:100%;container-type:size}.movies_page{grid-template-columns:minmax(300px, 360px) minmax(280px, var(--story)) 6px minmax(0, 1fr);height:100%;display:grid}.movies_page[data-alone]{grid-template-columns:minmax(300px,360px) minmax(0,1fr)}.movies_side{flex-direction:column;gap:22px;min-width:0;padding:14px 16px 20px;display:flex;overflow:auto}.movies_part{min-width:0}.movies_story{flex-direction:column;min-width:0;min-height:0;padding:14px 16px 14px 8px;display:flex}.movies_tale{flex:1;min-height:160px}.movies_tale>div,.movies_tale textarea{height:100%}.movies_tale textarea{resize:none;padding:14px 18px;font-family:inherit;font-size:15px;line-height:1.65}.movies_peek{flex:0 45%;min-height:120px;margin-top:10px}.movies_right{min-width:0;padding:14px 16px 40px;overflow:auto}.movies_head{align-items:baseline;gap:10px;margin-bottom:8px;font-size:13px;display:flex}.movies_head h3{margin:0;font-size:15px;font-weight:600}.movies_cast{flex-direction:column;gap:6px;margin:0 0 8px;padding:0;list-style:none;display:flex}.movies_member{grid-template-columns:56px minmax(0,1fr) minmax(64px,92px) 26px 26px;align-items:center;gap:6px;display:grid}.movies_face{border:1px solid var(--cs-line);width:56px;height:56px;color:var(--cs-muted);border-radius:8px;flex:none;place-items:center;display:grid;overflow:hidden}.movies_face:hover{border-color:var(--cs-acc)}.movies_face img{object-fit:cover;width:100%;height:100%}.movies_called,.movies_what{min-width:0}.movies_member [data-on]{color:var(--cs-acc)}.movies_absent{color:var(--cs-muted);grid-column:2/-1;margin-top:-4px}.movies_cut{grid-template-columns:minmax(0,1fr) 260px;align-items:start;gap:18px;display:grid}.movies_cutPicture{text-align:center;min-width:0}.movies_cutRows{flex-direction:column;align-items:flex-start;gap:8px;display:flex}.movies_cutRow{border:1px solid var(--cs-line);border-radius:8px;grid-template-columns:minmax(0,1fr) 84px 26px;align-items:center;gap:6px;width:100%;padding:8px;display:grid}.movies_cutRow[data-active]{border-color:var(--cs-acc)}.movies_cutRow small{grid-column:1/-1}@media (width<=48em){.movies_cut{grid-template-columns:minmax(0,1fr)}}.movies_write{margin-top:8px}.movies_look{flex-direction:column;gap:6px;font-size:13px;display:flex}.movies_look>span{font-size:15px;font-weight:600}.movies_scenes{flex-direction:column;gap:10px;margin:0 0 10px;padding:0;list-style:none;display:flex}.movies_scene{border:1px solid var(--cs-line);background:#ffffff04;border-radius:10px;padding:8px 10px 10px}.movies_scene[data-busy]{opacity:.6}.movies_bar{flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:6px;font-size:13px;display:flex}.movies_who{color:var(--cs-muted);align-items:center;gap:4px;display:flex}.movies_who img{object-fit:cover;border-radius:50%;width:22px;height:22px}.movies_told{align-items:flex-start;gap:10px;display:flex}.movies_video{flex:none;width:132px}.movies_video img{object-fit:cover;border-radius:6px;width:100%;max-height:150px;display:block}.movies_words{flex-direction:column;flex:1;gap:6px;min-width:0;display:flex}.movies_shot{align-items:flex-start;gap:6px;display:flex}.movies_text{flex:1;min-width:0}.movies_after{flex-wrap:wrap;align-items:center;gap:10px;display:flex}.movies_reads{background:var(--cs-line);font-family:var(--cs-mono);white-space:pre-wrap;-webkit-user-select:text;user-select:text;border-radius:6px;margin:10px 0 0;padding:8px 10px;font-size:12px;line-height:1.5}.movies_list{grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;display:grid}.movies_movie{border:1px solid var(--cs-line);border-radius:10px;position:relative;overflow:hidden}.movies_movie:hover{border-color:var(--cs-acc)}.movies_open{text-align:left;width:100%;display:block}.movies_still{aspect-ratio:16/9;object-fit:cover;background:var(--cs-line);width:100%;display:block}.movies_name{text-overflow:ellipsis;white-space:nowrap;padding:8px 10px 0;font-weight:600;display:block;overflow:hidden}.movies_says{color:var(--cs-muted);padding:2px 44px 10px 10px;font-size:13px;display:block}.movies_drop{position:absolute;bottom:6px;right:6px}@container (width<=82rem){.movies_page{grid-template-rows:auto minmax(0,1fr);grid-template-columns:minmax(280px,38%) minmax(0,1fr)}.movies_page[data-alone]{grid-template-rows:minmax(0,1fr)}.movies_page:not([data-alone]) .movies_side{grid-column:1;max-height:46cqh}.movies_page:not([data-alone]) .movies_story{grid-area:2/1;padding-left:16px}.movies_divider{display:none}.movies_right{grid-area:1/2/3}}@container (width<=52rem){.movies_page,.movies_page[data-alone]{display:block;overflow:auto}.movies_side,.movies_right{overflow:visible;max-height:none!important}.movies_story{padding-left:16px}.movies_tale textarea{min-height:45vh}}@media (width<=48em){.movies_title{flex:100px;width:130px}.movies_status{display:none}.movies_video{width:76px}}\n/*$vite$:1*/" }));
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
// ../extensions/movies/page/draft.ts
var import__given_comfyshelf = require__given_comfyshelf();
var import__given_react = require__given_react();
var made$1 = 0;
var key = () => `new-${++made$1}`;
/** What somebody or something can be, offered as the word is typed. */
var WHAT = [
	"woman",
	"man",
	"girl",
	"boy",
	"person",
	"dog",
	"cat",
	"place",
	"room",
	"street",
	"car",
	"object"
];
var newShot = (text = "") => ({
	text,
	seconds: null,
	fixed: false
});
var newScene = (place = "") => ({
	key: key(),
	place,
	shots: [newShot()]
});
var newMember = (x = {}) => ({
	name: "",
	also: [],
	what: "",
	look: "",
	voice: "",
	picture: null,
	box: null,
	...x
});
var draftOf = (m) => ({
	title: m.title,
	story: m.story,
	look: m.look,
	language: m.language,
	path: m.path,
	settings: m.settings,
	music: m.music,
	keep: m.keep,
	longest: m.longest,
	cast: m.cast,
	scenes: m.scenes.map((s) => ({
		key: `scene-${s.id}`,
		id: s.id,
		place: s.place,
		shots: s.shots.map(({ text, seconds, fixed }) => ({
			text,
			seconds,
			fixed
		}))
	}))
});
/** As it is sent. Somebody without a name yet is not sent: nothing in the script can be them. */
var sent = (d) => ({
	...d,
	scenes: d.scenes.map(({ id, place, shots }) => ({
		id: id ?? null,
		place,
		shots
	})),
	cast: d.cast.map(({ thumb: _t, file: _f, ...x }) => x)
});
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
/** The cast with who was taken from pictures (Cut.tsx): somebody of it as they are now, the others added. Somebody left
*  without a name gets one of their own: Person 3. */
function taken(d, all) {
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
			let n = next.cast.length + 1;
			while (next.cast.some((m) => m.name === `Person ${n}`)) n++;
			next = {
				...next,
				cast: [...next.cast, newMember({
					...look,
					name: t.name || `Person ${n}`,
					what: t.what || (t.name ? "" : "person")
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
var moviePath = (id) => `${listPath}/${id}`;
var useMovies = () => (0, import__given_comfyshelf.useServer)(listPath, [CHANGED]);
var useWriters = () => (0, import__given_comfyshelf.useServer)(`${ROOT}/writers`, [
	"download.ended",
	"engine.back",
	"engine.nodes"
]);
/** The templates that make scenes, and what each makes them with ("MiniMax H3, 8 steps"). */
var waysNow = () => import__given_comfyshelf.templates.now().filter((t) => t.scenes);
var wayOf = (t) => /\((.+)\)$/.exec(t.menu)?.[1] ?? t.menu;
function useWays() {
	const [ways, set] = (0, import__given_react.useState)(waysNow);
	(0, import__given_react.useEffect)(() => {
		import__given_comfyshelf.templates.read().then(() => set(waysNow()));
	}, []);
	return ways;
}
/** A movie begun with these pictures as its cast. */
async function begin(pictures = []) {
	await import__given_comfyshelf.templates.read();
	const way = await (0, import__given_comfyshelf.firstReady)(waysNow(), (t) => ({ template: t.path }));
	const m = await (0, import__given_comfyshelf.call)("POST", listPath, {
		pictures: pictures.map((p) => p.id),
		path: way?.path ?? ""
	});
	(0, import__given_comfyshelf.setServer)(moviePath(m.id), m);
	return m;
}
var beginWith = (pictures) => void begin(pictures).then((m) => (0, import__given_comfyshelf.openWork)("movies", String(m.id), nameOf(m))).catch(import__given_comfyshelf.toastError);
var nameOf = (m) => m.title || "Untitled movie";
var useVideos = (0, import__given_comfyshelf.createStore)(() => ({ of: {} }));
var asking;
var readVideos = () => {
	clearTimeout(asking);
	asking = setTimeout(() => void (0, import__given_comfyshelf.call)("GET", `${ROOT}/videos`).then((of) => useVideos.setState({ of })).catch(() => {}), 300);
};
(0, import__given_comfyshelf.onEvent)([CHANGED, "stream.back"], readVideos);
readVideos();
var WAIT = 500;
/** One movie: the server's (its videos, what the model reads...), and the script as it is being written here, saved a
*  moment after each change. Changed elsewhere (another tab, the language model): shown as it is now, unless this page has
*  changes of its own on their way, which the server refuses when they were made on an older script. */
function useMovie(id) {
	const { data, error } = (0, import__given_comfyshelf.useServer)(moviePath(id), [CHANGED]);
	const [draft, setDraft] = (0, import__given_react.useState)(null), [failed, setFailed] = (0, import__given_react.useState)(null);
	const now = (0, import__given_react.useRef)(null), rev = (0, import__given_react.useRef)(-1), dirty = (0, import__given_react.useRef)(false), saving = (0, import__given_react.useRef)(null), timer = (0, import__given_react.useRef)(void 0);
	const show = (0, import__given_react.useCallback)((d) => {
		now.current = d;
		setDraft(d);
	}, []);
	(0, import__given_react.useEffect)(() => {
		if (!data || data.rev === rev.current || dirty.current || saving.current || data.rev < rev.current) return;
		rev.current = data.rev;
		show(draftOf(data));
	}, [data, show]);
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
				(0, import__given_comfyshelf.setServer)(moviePath(id), m);
				setFailed(null);
				return true;
			} catch (e) {
				if ((0, import__given_comfyshelf.statusOf)(e) === 409) {
					const m = await (0, import__given_comfyshelf.call)("GET", moviePath(id));
					rev.current = m.rev;
					dirty.current = false;
					show(draftOf(m));
					(0, import__given_comfyshelf.setServer)(moviePath(id), m);
					(0, import__given_comfyshelf.toast)(e.message);
				} else {
					dirty.current = true;
					setFailed(e.message);
				}
				return false;
			}
		})();
		saving.current = doing;
		const ok = await doing;
		saving.current = null;
		if (dirty.current && ok) timer.current = setTimeout(() => void save(), WAIT);
		return ok;
	}, [id, show]);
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
	return {
		movie: data,
		error,
		draft,
		change,
		ask: (0, import__given_react.useCallback)(async (method, what, body, movie = (r) => r) => {
			try {
				if (!await save()) return null;
				const r = await (0, import__given_comfyshelf.call)(method, `${moviePath(id)}/${what}`, body);
				(0, import__given_comfyshelf.setServer)(moviePath(id), movie(r));
				return r;
			} catch (e) {
				(0, import__given_comfyshelf.toastError)(e);
				return null;
			}
		}, [id, save]),
		failed
	};
}
var Movie_module_default = {
	space: "movies_space",
	title: "movies_title",
	status: "movies_status",
	fits: "movies_fits",
	page: "movies_page",
	side: "movies_side",
	part: "movies_part",
	story: "movies_story",
	tale: "movies_tale",
	peek: "movies_peek",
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
	scene: "movies_scene",
	bar: "movies_bar",
	who: "movies_who",
	told: "movies_told",
	video: "movies_video",
	words: "movies_words",
	shot: "movies_shot",
	text: "movies_text",
	after: "movies_after",
	reads: "movies_reads",
	list: "movies_list",
	movie: "movies_movie",
	open: "movies_open",
	still: "movies_still",
	name: "movies_name",
	says: "movies_says",
	drop: "movies_drop",
	divider: "movies_divider"
};
// ../extensions/movies/page/Home.tsx
var import_jsx_runtime = (/* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.jsx;
})))();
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
	const start = async () => {
		try {
			const m = await begin();
			open(m.id, nameOf(m));
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.TabView, {
		keep: "movies",
		tools: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Text, {
				size: "sm",
				c: "dimmed",
				children: data ? (0, import__given_comfyshelf.plural)(data.length, "movie") : "Loading…"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
				size: "compact-sm",
				tone: "primary",
				onClick: start,
				children: "New movie"
			})
		] }),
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
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: Movie_module_default.drop,
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "trash",
						label: `Delete ${nameOf(m)}`,
						size: 28,
						iconSize: 16,
						onClick: () => void drop(m)
					})
				})]
			}, m.id))
		})]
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
function Cut({ pictures, member, onDone, onClose }) {
	const [all, setAll] = (0, import__given_react.useState)(() => pictures.map((picture, i) => ({
		picture,
		rows: [row(i === 0 && member ? member : {})]
	})));
	const [k, setK] = (0, import__given_react.useState)(0), [active, setActive] = (0, import__given_react.useState)(null);
	const { picture, rows } = all[k], last = k === all.length - 1, named = (r, i) => r.name.trim() || `Person ${i + 1}`;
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
		title: member?.name ? `Picture of ${member.name}` : "Who is in the picture?",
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
							data: WHAT,
							value: r.what,
							onChange: (v) => set(r.key, { what: v }),
							placeholder: "woman",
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
					children: member ? "Done" : "Add to the cast"
				}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					tone: "primary",
					onClick: () => setK(k + 1),
					children: "Next"
				})]
			})]
		})] })
	});
}
// ../extensions/movies/page/Cast.tsx
function Cast({ w, there }) {
	const { draft, change } = w, [open, setOpen] = (0, import__given_react.useState)(null), cast = draft.cast;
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
			title: `Choose a picture of ${m.name || "them"}`,
			kind: "images",
			many: false
		});
		if (c) setCutting({
			at: i,
			pictures: [pictureOf(c)]
		});
	};
	const add = async () => {
		const cards = await (0, import__given_comfyshelf.pick)({
			title: "Add to the cast",
			kind: "images",
			many: true
		});
		if (cards.length) setCutting({ pictures: cards.map(pictureOf) });
	};
	const twice = (m) => !!m.name.trim() && cast.filter((x) => x.name.trim() === m.name.trim()).length > 1;
	const shown = open != null ? cast[open] : void 0;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: Movie_module_default.part,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("header", {
				className: Movie_module_default.head,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: "Cast" })
			}),
			!cast.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "People, places and things, by the names the story gives them." }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
				className: Movie_module_default.cast,
				children: cast.map((m, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
					className: Movie_module_default.member,
					"data-member": m.name,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Clickable, {
							className: Movie_module_default.face,
							title: m.picture != null ? "Cut out or change the picture" : "Choose a picture",
							"aria-label": `Picture of ${m.name || "somebody"}`,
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
							data: WHAT,
							value: m.what,
							onChange: (v) => set(i, { what: v }),
							placeholder: "woman",
							"aria-label": `What ${m.name || "it"} is`
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "settings",
							label: `Look and voice of ${m.name || "somebody"}`,
							size: 26,
							iconSize: 15,
							"data-on": !!(m.look || m.voice || m.also.length) || void 0,
							onClick: () => setOpen(i)
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "trash",
							label: `Remove ${m.name || "somebody"}`,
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
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
				gap: 6,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					size: "compact-sm",
					onClick: () => void add(),
					children: "Add from pictures..."
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
					size: "compact-sm",
					onClick: () => change((d) => ({
						...d,
						cast: [...d.cast, newMember()]
					})),
					children: "Add without a picture"
				})]
			}),
			cutting && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Cut, {
				pictures: cutting.pictures,
				member: cutting.at != null ? {
					at: cutting.at,
					...cast[cutting.at]
				} : void 0,
				onClose: () => setCutting(null),
				onDone: (all) => {
					change((d) => taken(d, all));
					setCutting(null);
				}
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
				opened: !!shown,
				onClose: () => setOpen(null),
				title: shown?.name || "Look and voice",
				size: 520,
				children: shown && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.DialogBody, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.FormGrid, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
						label: "Other names",
						tip: "What else the story calls them, such as the waitress. Each means the same person.",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TagsField, {
							value: shown.also,
							onChange: (v) => set(open, { also: v }),
							"aria-label": "Other names"
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
						label: "Look",
						tip: "How they look, for somebody without a picture: a tall man in a grey suit. It is said in every scene they are in. With a picture, the picture is what counts.",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
							minRows: 2,
							maxRows: 6,
							value: shown.look,
							onChange: (v) => set(open, { look: v }),
							placeholder: "a tall man in a grey suit",
							"aria-label": "Look"
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
						label: "Voice",
						tip: "How they sound when they speak. It is said in every scene they speak in, so the voice changes less from one scene to the next.",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextField, {
							value: shown.voice,
							onChange: (v) => set(open, { voice: v }),
							placeholder: "low, a little hoarse",
							"aria-label": "Voice"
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
// ../extensions/movies/page/Scenes.tsx
var STATE = {
	adding: "Adding to the queue",
	waiting: "Waiting",
	running: "Being made",
	done: "Done",
	failed: "Failed",
	none: "Not made"
};
function Scenes({ w, onAgain }) {
	const { draft, change, movie } = w, { scenes } = draft, saved = new Map(movie?.scenes.map((x) => [x.id, x]));
	const total = movie?.scenes.reduce((a, x) => a + x.seconds, 0) ?? 0;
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
				] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "muted",
					children: total ? (0, import__given_comfyshelf.dur)(total) : ""
				})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
				className: Movie_module_default.scenes,
				children: order.ids.map((key, i) => {
					const x = scenes.find((y) => y.key === key);
					return x && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Scene, {
						at: i + 1,
						x,
						was: x.id != null ? saved.get(x.id) : void 0,
						cast: draft.cast,
						longest: draft.longest,
						rows: order.row(key),
						busy: !!movie?.writing && (movie.writing.scene == null || movie.writing.scene === x.id),
						locked: !!movie?.writing,
						writes: movie?.writing && movie.writing.scene != null && movie.writing.scene === x.id ? movie.writing.id : null,
						onStop: () => void w.ask("DELETE", "direct"),
						handle: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.SortHandle, { ...order.handle(key, `Move scene ${i + 1}`) }),
						set: (f) => set(key, f),
						onRemove: () => change((d) => ({
							...d,
							scenes: d.scenes.filter((y) => y.key !== key)
						})),
						onAgain,
						onWrite: (wish) => void w.ask("POST", "direct", {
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
function Scene({ at, x, was, cast, longest, rows, handle, busy, locked, writes, onStop, set, onRemove, onAgain, onWrite }) {
	const [told, setTold] = (0, import__given_react.useState)(false), lasts = x.shots.map((_, i) => was?.shots[i]?.lasts ?? 3), long = lasts.reduce((a, b) => a + b, 0) > longest;
	const shot = (i, v) => set((y) => ({
		...y,
		shots: y.shots.map((z, k) => k === i ? {
			...z,
			...v
		} : z)
	}));
	const state = was?.stale ? "Changed since" : busy ? "Being written" : STATE[was?.state ?? "none"];
	const again = async () => {
		const wish = await (0, import__given_comfyshelf.askText)({
			title: `Write scene ${at} again`,
			message: "A language model writes this scene again. Say what should change.",
			action: "Write",
			input: {
				label: "What should change",
				value: "",
				multiline: true
			}
		});
		if (wish != null) onWrite(wish);
	};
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
						children: was ? `${was.seconds} s` : ""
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
						disabled: locked || x.id == null,
						onClick: () => void again()
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "scan",
						label: "Make again",
						tip: "Make again with another seed",
						size: 28,
						iconSize: 16,
						disabled: !was?.video,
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
					title: "Show in the side panel",
					"aria-label": `Scene ${at}'s video`,
					onClick: () => import__given_comfyshelf.panel.open(was.video.id),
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
						x.shots.map((y, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: Movie_module_default.shot,
							"data-shot": i + 1,
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
									className: Movie_module_default.text,
									minRows: 1,
									maxRows: 10,
									value: y.text,
									onChange: (v) => shot(i, { text: v }),
									"aria-label": `Scene ${at}, shot ${i + 1}`,
									placeholder: i ? "Close-up of George. He looks away." : "Wide shot. Paula looks at George."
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
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
									size: "compact-xs",
									onClick: () => set((y) => ({
										...y,
										shots: [...y.shots, newShot()]
									})),
									children: "Add shot"
								}),
								was?.problem && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, {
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
								})
							]
						})
					]
				})]
			}),
			writes != null && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.WrittenSoFar, { id: writes }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
				size: "compact-xs",
				onClick: onStop,
				children: "Stop"
			})] }),
			told && was && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: Movie_module_default.reads,
				"data-reads": true,
				children: was.told
			})
		]
	});
}
// ../extensions/movies/page/Story.tsx
var KEPT$1 = "comfyshelf.movies.writer";
function Story({ w }) {
	const { draft, change, movie } = w, { data: writers } = useWriters(), [chosen, setChosen] = (0, import__given_react.useState)(() => {
		try {
			return localStorage.getItem(KEPT$1);
		} catch {
			return null;
		}
	});
	const here = writers?.filter((x) => x.here) ?? [], model = here.find((x) => x.file === chosen) ?? here[0], writing = !!movie?.writing && movie.writing.scene == null;
	const write = async () => {
		if (draft.scenes.some((x) => x.place.trim() || x.shots.some((y) => y.text.trim())) && !await (0, import__given_comfyshelf.ask)({
			title: "Write the scenes again?",
			message: "The scenes there are now will be replaced by new ones. The videos made from them stay in the gallery.",
			action: "Write again",
			danger: true
		})) return;
		await w.ask("POST", "direct", { model: model?.file ?? null });
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		className: Movie_module_default.story,
		"data-story": true,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
				className: Movie_module_default.head,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: "Story" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "muted",
					children: "Any language"
				})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
				className: Movie_module_default.tale,
				autosize: false,
				value: draft.story,
				onChange: (v) => change({ story: v }),
				"aria-label": "Story",
				placeholder: "Paula looks at George, and George pretends not to notice. John comes in and stares at them for a few seconds. \"You came,\" says Paula."
			}),
			writing && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: Movie_module_default.peek,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.WrittenSoFar, {
					id: movie.writing.id,
					fill: true
				})
			}),
			!!movie?.note && !writing && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Notice, {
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
							try {
								if (v) localStorage.setItem(KEPT$1, v);
							} catch {}
						},
						"aria-label": "Language model",
						title: "The language model that writes the scenes"
					}),
					writers && !here.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Needs, { of: "movies:writing" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
					!draft.scenes.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						onClick: () => change({ scenes: [newScene()] }),
						children: "Add a scene by hand"
					}),
					writing && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						onClick: () => void w.ask("DELETE", "direct"),
						children: "Stop"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						tone: draft.scenes.length ? "default" : "primary",
						loading: writing,
						disabled: !model || !draft.story.trim() || !!movie?.writing,
						onClick: write,
						children: "Write the scenes"
					})
				]
			})
		]
	});
}
// ../extensions/movies/page/MovieView.tsx
function MovieView({ id, rename, home }) {
	const w = useMovie(id), title = w.draft?.title;
	(0, import__given_react.useEffect)(() => {
		if (title !== void 0) rename(nameOf({ title }));
	}, [title, rename]);
	if (!w.draft || !w.movie) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TabView, {
		tools: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			size: "compact-sm",
			onClick: home,
			children: "All movies"
		}),
		children: w.error ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, {
			tone: "error",
			children: (0, import__given_comfyshelf.errorText)(w.error)
		}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "Loading…" })
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Written, {
		w,
		movie: w.movie,
		home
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
function Written({ w, movie, home }) {
	const draft = w.draft, ways = useWays(), [settings, setSettings] = (0, import__given_react.useState)(false), [busy, setBusy] = (0, import__given_react.useState)(false);
	const pictures = draft.cast.flatMap((m) => m.picture != null && m.thumb ? [m.picture] : []);
	const form = (0, import__given_comfyshelf.useTemplate)(draft.path, pictures[0] ?? null, movie.settings), changed = JSON.stringify(form.changed);
	const { change } = w, page = (0, import__given_react.useRef)(null), [share, setShare] = useStoryShare(), split = draft.scenes.length > 0;
	(0, import__given_react.useEffect)(() => {
		if (changed !== JSON.stringify(draft.settings) && form.data) change({ settings: JSON.parse(changed) });
	}, [changed]);
	(0, import__given_react.useEffect)(() => {
		if (ways.length && !ways.some((t) => t.path === draft.path)) change({ path: ways[0].path });
	}, [
		ways,
		draft.path,
		change
	]);
	const n = movie.to_make, needs = {
		template: draft.path,
		values: form.changed
	}, missing = (0, import__given_comfyshelf.useNeeds)(draft.path ? needs : null).ready === false;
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
	const longest = Math.max(5, ...movie.scenes.map((x) => x.seconds));
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.TabView, {
		flush: true,
		tools: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
				size: "compact-sm",
				onClick: home,
				children: "All movies"
			}),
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
			draft.path && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Needs, { of: needs }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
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
				disabled: !n || missing || !!movie.writing,
				onQueue: (f) => void make(f)
			})
		] }),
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
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Cast, {
							w,
							there: new Set(movie.scenes.flatMap((x) => x.who))
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
							className: Movie_module_default.look,
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "In every scene" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TextArea, {
								minRows: 2,
								maxRows: 8,
								value: draft.look,
								onChange: (v) => change({ look: v }),
								placeholder: "35mm film, warm light, muted colours.",
								"aria-label": "In every scene"
							})]
						})]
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
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
			opened: settings,
			onClose: () => setSettings(false),
			title: "Movie settings",
			size: 620,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.DialogBody, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.FormGrid, { children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
					label: "Made with",
					tip: "The template that makes the scenes. A movie can be tried with a fast one, then made again with another.",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
						data: ways.map((t) => ({
							value: t.path,
							label: wayOf(t)
						})),
						value: draft.path,
						onChange: (v) => v && change({ path: v }),
						"aria-label": "Made with"
					})
				}),
				pictures.length ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TemplateSettings, {
					form,
					without: ["Prompt", "Seconds"]
				}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
					full: true,
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: "The template's settings are shown once somebody in the cast has a picture." })
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
					label: "Longest scene",
					tip: "How long a scene may be. A longer scene keeps its people, place and voices together for longer, but takes more memory, and the model was made for up to 15 seconds.",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.NumberField, {
						kind: "int",
						min: 5,
						max: 60,
						suffix: " s",
						value: draft.longest,
						onChange: (v) => typeof v === "number" && v >= 5 && change({ longest: Math.min(60, v) }),
						"aria-label": "Longest scene"
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
					label: "Shots in",
					tip: "The language the shots are written in when a language model writes the scenes. Video models follow English best. What somebody says stays in its own language.",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dropdown, {
						data: [{
							value: "en",
							label: "English"
						}, {
							value: "story",
							label: "The language of the story"
						}],
						value: draft.language,
						onChange: (v) => v && change({ language: v }),
						"aria-label": "Shots in"
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.FormRow, {
					label: "Music",
					tip: "Lets each scene have background music of its own. The music of one scene does not go on in the next, so without it one track can be laid over the whole movie in the video editor.",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Toggle, {
						checked: draft.music,
						onChange: (v) => change({ music: v }),
						label: "Each scene has its own"
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.KeepOriginal, {
					value: draft.keep,
					onChange: (v) => change({ keep: v }),
					label: "Keep earlier versions",
					tip: "When scenes change and the movie is joined again, the one before stays in the gallery. Off: it goes to the trash."
				})
			] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
				justify: "space-between",
				mt: "md",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.TemplateMemory, {
						form,
						path: draft.path,
						pictures: pictures.slice(0, 2),
						values: { Seconds: longest }
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: Movie_module_default.space }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						tone: "primary",
						onClick: () => setSettings(false),
						children: "Done"
					})
				]
			})] })
		})]
	});
}
// ../extensions/movies/page/index.tsx
var apps = [{
	id: "movies",
	label: "Movies",
	icon: "theater",
	order: 20,
	View: ({ item, turn, rename }) => /^\d+$/.test(item) ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MovieView, {
		id: Number(item),
		rename,
		home: () => turn("")
	}, item) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Home, { open: (id, title) => turn(String(id), title) })
}];
var imageMenu = [{
	id: "movie",
	label: "Start a movie with it",
	order: 60,
	inside: "video",
	entry: (it, picked) => !(0, import__given_comfyshelf.isVideo)(it.path) && waysNow().length ? {
		label: "Movie...",
		title: "A story in scenes, with who is in the pictures",
		run: () => beginWith(picked.filter((c) => !c.making && !(0, import__given_comfyshelf.isVideo)(c.path)))
	} : null
}, {
	id: "its_movie",
	label: "Open its movie",
	order: 30,
	entry: (it, picked) => {
		const id = picked.length > 1 && picked.includes(it) ? void 0 : useVideos.getState().of[it.id];
		return id != null ? {
			label: "Open its movie",
			run: () => (0, import__given_comfyshelf.openWork)("movies", String(id))
		} : null;
	}
}];
export { apps, imageMenu };
