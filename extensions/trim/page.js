// Built from page/ (npm run extensions in web/). Change that, not this.
document.head.appendChild(Object.assign(document.createElement('style'), { textContent: ".trim_trim{flex-direction:column;gap:8px;display:flex}.trim_range{font-variant-numeric:tabular-nums;white-space:nowrap;text-overflow:ellipsis;flex:1;min-width:0;font-size:13px;overflow:hidden}.trim_of{color:var(--cs-muted)}.trim_video{object-fit:contain;background:#000;border-radius:8px;width:100%;max-height:42vh;margin-bottom:10px;display:block}\n/*$vite$:1*/" }));
// \0rolldown/runtime.js
var __commonJSMin = (cb, mod) => () => (mod || (cb((mod = { exports: {} }).exports, mod, mod.exports), cb = null), mod.exports);
// \0given:react.cjs
var require__given_react = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.React;
}));
// \0given:comfyshelf.cjs
var require__given_comfyshelf = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.app;
}));
// ../extensions/trim/page/Trim.module.css
var import__given_react = require__given_react();
var import__given_comfyshelf = require__given_comfyshelf();
var Trim_module_default = {
	trim: "trim_trim",
	range: "trim_range",
	of: "trim_of",
	video: "trim_video"
};
// ../extensions/trim/page/Cutter.tsx
var import_jsx_runtime = (/* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.jsx;
})))();
/** Seconds as a phone's editor says them: 4.25 s, or 1:04.25 past a minute. */
var secs = (t) => t < 60 ? `${t.toFixed(2)} s` : `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, "0")}`;
/** The frame the video shows, as it moves (stepping, seeking, playing). The element may mount after this: looked for
* until it is there. */
function useFrameShown(id, fps, video) {
	const [f, setF] = (0, import__given_react.useState)(null);
	(0, import__given_react.useEffect)(() => {
		let v, t;
		const read = () => v && setF((0, import__given_comfyshelf.frameAt)(v.currentTime, fps));
		const attach = () => {
			v = video();
			if (!v) return false;
			for (const e of [
				"timeupdate",
				"seeked",
				"loadedmetadata"
			]) v.addEventListener(e, read);
			read();
			return true;
		};
		if (!attach()) t = setInterval(() => {
			if (attach()) clearInterval(t);
		}, 250);
		return () => {
			clearInterval(t);
			for (const e of [
				"timeupdate",
				"seeked",
				"loadedmetadata"
			]) v?.removeEventListener(e, read);
		};
	}, [id, fps]);
	return f;
}
/** The video cut to these frames (the server's part: ../server.py): the new video's id. */
var cut = async (d, { range: [start, end], keep }) => (await (0, import__given_comfyshelf.call)("POST", `/api/x/trim/videos/${d.id}`, {
	start: (start + .5) / d.fps,
	end: (end + .5) / d.fps,
	keep_original: keep
})).id;
/** button: the one that trims, on the strip's own line. onPart: told the part whenever it changes, for a button that
*  is somewhere else. */
function Cutter({ d, video, button, onPart }) {
	const fps = d.fps, count = d.frame_count ?? 0, last = Math.max(0, count - 1);
	const [range, setRange] = (0, import__given_react.useState)([0, last]), [active, setActive] = (0, import__given_react.useState)("end");
	const [keep, setKeep] = (0, import__given_react.useState)(false);
	(0, import__given_react.useEffect)(() => {
		setRange([0, last]);
		setActive("end");
	}, [d.id, last]);
	const shown = useFrameShown(d.id, fps, video);
	const go = (f) => {
		const v = video();
		if (v) {
			v.pause();
			v.currentTime = (f + .5) / fps;
		}
	};
	const [start, end] = range, changed = start > 0 || end < last;
	const part = {
		range,
		changed,
		keep
	};
	(0, import__given_react.useEffect)(() => {
		onPart?.({
			range: [start, end],
			changed,
			keep
		});
	}, [
		start,
		end,
		changed,
		keep
	]);
	const nudge = (by) => {
		const [a, b] = range;
		const next = active === "start" ? [Math.min(b, Math.max(0, a + by)), b] : [a, Math.max(a, Math.min(last, b + by))];
		setRange(next);
		go(next[active === "start" ? 0 : 1]);
	};
	const which = active === "start" ? "start" : "end";
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: Trim_module_default.trim,
		"data-viewer": true,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.RangeStrip, {
				count,
				value: range,
				at: shown,
				active,
				onActive: setActive,
				label: "Keep",
				onChange: (v, moved) => {
					setRange(v);
					setActive(moved);
					go(v[moved === "start" ? 0 : 1]);
				},
				onSeek: go,
				children: (d.frames ?? []).map((src) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
					src,
					alt: "",
					draggable: false
				}, src))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
				gap: 4,
				wrap: "nowrap",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "prev",
						label: `Move the ${which} back one frame`,
						tip: false,
						onClick: () => nudge(-1)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "next",
						label: `Move the ${which} forward one frame`,
						tip: false,
						onClick: () => nudge(1)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
						className: Trim_module_default.range,
						title: `${secs(start / fps)} to ${secs((end + 1) / fps)}`,
						children: [secs((end - start + 1) / fps), changed && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: Trim_module_default.of,
							children: [" of ", secs(count / fps)]
						})]
					}),
					changed && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.GhostButton, {
						size: "compact-sm",
						onClick: () => {
							setRange([0, last]);
						},
						children: "Reset"
					}),
					button?.(part)
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Check, {
				size: "xs",
				label: "Keep the original",
				checked: keep,
				onChange: setKeep
			})
		]
	});
}
// ../extensions/trim/page/index.tsx
function Trim({ d }) {
	const [busy, setBusy] = (0, import__given_react.useState)(false);
	const save = async (part) => {
		const { keep } = part;
		setBusy(true);
		try {
			const id = await cut(d, part);
			import__given_comfyshelf.refresh.images();
			import__given_comfyshelf.panel.show(id);
			(0, import__given_comfyshelf.toast)(keep ? "The trimmed video is in the gallery beside the original. The original is also kept as its artifact." : "The trimmed video took the original's place. The original is kept as its artifact.");
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		} finally {
			setBusy(false);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Cutter, {
		d,
		video: import__given_comfyshelf.player,
		button: (part) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			size: "compact-sm",
			tone: "primary",
			disabled: !part.changed || busy,
			loading: busy,
			onClick: () => void save(part),
			children: "Trim"
		})
	});
}
/** New task's step: the video, and the same strip under it. Trim and continue: the task goes on with the part kept. */
var Step = ({ it, next, foot }) => {
	const video = (0, import__given_react.useRef)(null), [busy, setBusy] = (0, import__given_react.useState)(false);
	const [part, setPart] = (0, import__given_react.useState)(null);
	const go = async () => {
		if (!part) return;
		setBusy(true);
		try {
			const id = await cut(it, part);
			import__given_comfyshelf.refresh.images();
			next(id);
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
			setBusy(false);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)("video", {
			ref: video,
			className: Trim_module_default.video,
			src: it.file,
			poster: it.thumb,
			controls: true,
			muted: true,
			playsInline: true,
			preload: "metadata",
			"aria-label": "The video"
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Cutter, {
			d: it,
			video: () => video.current,
			onPart: setPart
		}),
		foot(/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
			tone: "primary",
			disabled: !part?.changed || busy,
			loading: busy,
			onClick: () => void go(),
			children: "Trim and continue"
		}))
	] });
};
var sections = [{
	id: "trim",
	title: "Frames",
	order: 5,
	when: (d) => !!d.fps && !!d.frame_count && !d.making,
	View: Trim
}];
var taskSteps = [{
	id: "trim",
	title: "Trim the video",
	order: 10,
	when: (d) => !!d.fps && (d.frame_count ?? 0) > 1 && !d.making,
	View: Step
}];
export { sections, taskSteps };
