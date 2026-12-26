// Built from page/ (npm run extensions in web/). Change that, not this.
document.head.appendChild(Object.assign(document.createElement('style'), { textContent: ".trim_trim{flex-direction:column;gap:8px;display:flex}.trim_range{font-variant-numeric:tabular-nums;white-space:nowrap;text-overflow:ellipsis;flex:1;min-width:0;font-size:13px;overflow:hidden}.trim_of{color:var(--cs-muted)}\n/*$vite$:1*/" }));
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
	of: "trim_of"
};
// ../extensions/trim/page/index.tsx
var import_jsx_runtime = (/* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.jsx;
})))();
/** Seconds as a phone's editor says them: 4.25 s, or 1:04.25 past a minute. */
var secs = (t) => t < 60 ? `${t.toFixed(2)} s` : `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, "0")}`;
/** The frame the player shows, as it moves (stepping, seeking, playing). The player may mount after the panel:
* looked for until it is there. */
function useFrameShown(id, fps) {
	const [f, setF] = (0, import__given_react.useState)(null);
	(0, import__given_react.useEffect)(() => {
		let v, t;
		const read = () => v && setF((0, import__given_comfyshelf.frameAt)(v.currentTime, fps));
		const attach = () => {
			v = (0, import__given_comfyshelf.player)();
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
function Trim({ d }) {
	const fps = d.fps, count = d.frame_count ?? 0, last = Math.max(0, count - 1);
	const [range, setRange] = (0, import__given_react.useState)([0, last]), [active, setActive] = (0, import__given_react.useState)("end"), [busy, setBusy] = (0, import__given_react.useState)(false);
	const [keep, setKeep] = (0, import__given_react.useState)(false);
	(0, import__given_react.useEffect)(() => {
		setRange([0, last]);
		setActive("end");
	}, [d.id, last]);
	const shown = useFrameShown(d.id, fps);
	const go = (f) => {
		const v = (0, import__given_comfyshelf.player)();
		if (v) {
			v.pause();
			v.currentTime = (f + .5) / fps;
		}
	};
	const [start, end] = range, changed = start > 0 || end < last;
	const nudge = (by) => {
		const [a, b] = range;
		const next = active === "start" ? [Math.min(b, Math.max(0, a + by)), b] : [a, Math.max(a, Math.min(last, b + by))];
		setRange(next);
		go(next[active === "start" ? 0 : 1]);
	};
	const save = async () => {
		setBusy(true);
		try {
			const { id } = await (0, import__given_comfyshelf.call)("POST", `/api/x/trim/videos/${d.id}`, {
				start: (start + .5) / fps,
				end: (end + .5) / fps,
				keep_original: keep
			});
			import__given_comfyshelf.refresh.images();
			import__given_comfyshelf.panel.show(id);
			(0, import__given_comfyshelf.toast)(keep ? "The trimmed video is in the gallery beside the original. The original is also kept as its artifact." : "The trimmed video took the original's place. The original is kept as its artifact.");
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		} finally {
			setBusy(false);
		}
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
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "compact-sm",
						tone: "primary",
						disabled: !changed || busy,
						loading: busy,
						onClick: save,
						children: "Trim"
					})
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
var sections = [{
	id: "trim",
	title: "Frames",
	order: 5,
	when: (d) => !!d.fps && !!d.frame_count && !d.making,
	View: Trim
}];
export { sections };
