// Built from page/ (npm run extensions in web/). Change that, not this.
document.head.appendChild(Object.assign(document.createElement('style'), { textContent: ".merge_merge{grid-template-columns:minmax(300px,420px) 1fr;align-items:start;gap:16px;display:grid}.merge_list{flex-direction:column;gap:6px;max-height:62vh;margin:0;padding:0;list-style:none;display:flex;overflow:auto}.merge_row{border:1px solid var(--cs-line);background:0 0;border-radius:8px;align-items:center;gap:6px;padding:5px 6px;display:flex;position:relative}.merge_row[data-shown]{border-color:var(--cs-acc)}.merge_row[data-dragged]{opacity:.45}.merge_row[data-drop]:after{content:\"\";background:var(--cs-acc);border-radius:2px;height:3px;position:absolute;left:0;right:0}.merge_row[data-drop=before]:after{top:-5px}.merge_row[data-drop=after]:after{bottom:-5px}.merge_grip{cursor:grab;color:var(--cs-muted);letter-spacing:-3px;-webkit-user-select:none;user-select:none;padding:0 4px 0 2px}.merge_n{text-align:right;width:1.4em;color:var(--cs-muted);font-variant-numeric:tabular-nums;font-size:12px}.merge_thumb{cursor:pointer;background:#000;border:0;border-radius:5px;flex:none;width:64px;height:48px;padding:0;overflow:hidden}.merge_thumb img{object-fit:cover;width:100%;height:100%;display:block}.merge_name{white-space:nowrap;text-overflow:ellipsis;flex-direction:column;flex:1;min-width:0;font-size:13px;display:flex;overflow:hidden}.merge_muted{color:var(--cs-muted);font-size:12px}.merge_shown{flex-direction:column;gap:8px;min-width:0;display:flex}.merge_player{background:#000;border-radius:8px;width:100%;max-height:46vh}.merge_what{white-space:nowrap;text-overflow:ellipsis;font-size:13px;overflow:hidden}.merge_range{font-variant-numeric:tabular-nums;white-space:nowrap;flex:1;min-width:0;font-size:13px}.merge_foot{border-top:1px solid var(--cs-line);flex-wrap:wrap;grid-column:1/-1;align-items:center;gap:10px;padding-top:10px;display:flex}.merge_fit{color:var(--cs-muted);align-items:center;gap:8px;font-size:13px;display:inline-flex}.merge_fit[data-off]{opacity:.5}@media (width<=800px){.merge_merge{grid-template-columns:1fr}.merge_list{max-height:34vh}}\n/*$vite$:1*/" }));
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
// ../extensions/merge/page/Merge.module.css
var import__given_comfyshelf = require__given_comfyshelf();
var import__given_react = require__given_react();
var Merge_module_default = {
	merge: "merge_merge",
	list: "merge_list",
	row: "merge_row",
	grip: "merge_grip",
	n: "merge_n",
	thumb: "merge_thumb",
	name: "merge_name",
	muted: "merge_muted",
	shown: "merge_shown",
	player: "merge_player",
	what: "merge_what",
	range: "merge_range",
	foot: "merge_foot",
	fit: "merge_fit"
};
// ../extensions/merge/page/MergeWindow.tsx
var import_jsx_runtime = (/* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.jsx;
})))();
/** The videos chosen, in the order they were picked, while the window is open. */
var useMerge = (0, import__given_comfyshelf.createStore)(() => ({ cards: null }));
var open = (cards) => useMerge.setState({ cards });
var secs = (t) => t < 60 ? `${t.toFixed(2)} s` : `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, "0")}`;
var nameOf = (c) => c.path.split("/").pop() ?? "";
/** The video shown: played, and the part of it to use set on its frames. */
function Shown({ card, range, onRange, onTiming }) {
	const d = (0, import__given_comfyshelf.useImage)(card.id).data, video = (0, import__given_react.useRef)(null);
	const [active, setActive] = (0, import__given_react.useState)("end"), [at, setAt] = (0, import__given_react.useState)(null);
	const ready = d?.id === card.id && !!d.fps && !!d.frame_count;
	const fps = ready ? d.fps : 0, count = ready ? d.frame_count : 0, last = Math.max(0, count - 1);
	(0, import__given_react.useEffect)(() => {
		if (ready) onTiming({
			fps,
			count
		});
	}, [
		ready,
		fps,
		count
	]);
	const [a, b] = range ?? [0, last], changed = a > 0 || b < last;
	const go = (f) => {
		const v = video.current;
		if (v && fps) {
			v.pause();
			v.currentTime = (f + .5) / fps;
		}
	};
	const set = (r, moved) => {
		onRange(r[0] <= 0 && r[1] >= last ? null : r);
		setActive(moved);
		go(r[moved === "start" ? 0 : 1]);
	};
	const nudge = (by) => set(active === "start" ? [Math.min(b, Math.max(0, a + by)), b] : [a, Math.max(a, Math.min(last, b + by))], active);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: Merge_module_default.shown,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("video", {
				ref: video,
				className: Merge_module_default.player,
				src: card.file,
				poster: card.thumb,
				controls: true,
				muted: true,
				playsInline: true,
				onTimeUpdate: (e) => fps && setAt((0, import__given_comfyshelf.frameAt)(e.currentTarget.currentTime, fps))
			}, card.id),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Merge_module_default.what,
				title: nameOf(card),
				children: [card.prompt_alias ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.AliasText, { alias: card.prompt_alias }) : nameOf(card), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
					className: Merge_module_default.muted,
					children: [
						" · ",
						card.width,
						"×",
						card.height,
						card.model_alias || card.model ? ` · ${card.model_alias || card.model}` : ""
					]
				})]
			}),
			ready ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.RangeStrip, {
				count,
				value: [a, b],
				at,
				active,
				onActive: setActive,
				label: "Use",
				onChange: set,
				onSeek: go,
				children: (d.frames ?? []).map((src) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
					src,
					alt: "",
					draggable: false
				}, src))
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Group, {
				gap: 4,
				wrap: "nowrap",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "prev",
						label: `Move the ${active} back one frame`,
						tip: false,
						onClick: () => nudge(-1)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
						icon: "next",
						label: `Move the ${active} forward one frame`,
						tip: false,
						onClick: () => nudge(1)
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
						className: Merge_module_default.range,
						children: [secs((b - a + 1) / fps), changed && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: Merge_module_default.muted,
							children: [" of ", secs(count / fps)]
						})]
					}),
					changed && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.GhostButton, {
						size: "compact-sm",
						onClick: () => onRange(null),
						children: "Whole video"
					})
				]
			})] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Text, {
				size: "sm",
				c: "dimmed",
				children: "Reading the frames…"
			})
		]
	});
}
function Merge({ cards, onClose }) {
	const [order, setOrder] = (0, import__given_react.useState)(cards), [ranges, setRanges] = (0, import__given_react.useState)({}), [timing, setTiming] = (0, import__given_react.useState)({});
	const [shown, setShown] = (0, import__given_react.useState)(cards[0].id), [fit, setFit] = (0, import__given_react.useState)("crop"), [busy, setBusy] = (0, import__given_react.useState)(false);
	const [drag, setDrag] = (0, import__given_react.useState)(null), [drop, setDrop] = (0, import__given_react.useState)(null);
	const card = order.find((c) => c.id === shown) ?? order[0];
	const move = (id, to) => setOrder((o) => {
		const from = o.findIndex((c) => c.id === id);
		if (from < 0 || to === from) return o;
		const next = o.filter((c) => c.id !== id);
		next.splice(Math.max(0, Math.min(next.length, to)), 0, o[from]);
		return next;
	});
	const placed = () => {
		if (drag != null && drop && drop.id !== drag) setOrder((o) => {
			const it = o.find((c) => c.id === drag), rest = o.filter((c) => c.id !== drag), at = rest.findIndex((c) => c.id === drop.id) + (drop.after ? 1 : 0);
			return [
				...rest.slice(0, at),
				it,
				...rest.slice(at)
			];
		});
		setDrag(null);
		setDrop(null);
	};
	const length = (c) => {
		const t = timing[c.id], r = ranges[c.id];
		return r && t ? (r[1] - r[0] + 1) / t.fps : c.duration ?? null;
	};
	const total = order.reduce((a, c) => a + (length(c) ?? 0), 0), sized = order.some((c) => c.width !== order[0].width || c.height !== order[0].height);
	const merge = async () => {
		setBusy(true);
		try {
			const parts = order.map((c) => {
				const r = ranges[c.id], t = timing[c.id];
				return r && t ? {
					id: c.id,
					start: (r[0] + .5) / t.fps,
					end: (r[1] + .5) / t.fps
				} : { id: c.id };
			});
			const made = await (0, import__given_comfyshelf.call)("POST", "/api/x/merge/videos", {
				parts,
				fit
			});
			import__given_comfyshelf.refresh.images();
			import__given_comfyshelf.gallery.goTo(made.id);
			(0, import__given_comfyshelf.toast)(`${order.length} videos were merged into a new video. The videos merged are still in the gallery.`);
			onClose();
		} catch (e) {
			(0, import__given_comfyshelf.toastError)(e);
		} finally {
			setBusy(false);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: Merge_module_default.merge,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
				className: Merge_module_default.list,
				"aria-label": "Videos, in order",
				children: order.map((c, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
					className: Merge_module_default.row,
					draggable: true,
					"data-shown": c.id === card.id || void 0,
					"data-dragged": drag === c.id || void 0,
					"data-drop": drop?.id === c.id && drag !== c.id ? drop.after ? "after" : "before" : void 0,
					onDragStart: (e) => {
						setDrag(c.id);
						e.dataTransfer.effectAllowed = "move";
						e.dataTransfer.setData("text/plain", String(c.id));
					},
					onDragOver: (e) => {
						if (drag == null) return;
						e.preventDefault();
						const r = e.currentTarget.getBoundingClientRect();
						setDrop({
							id: c.id,
							after: e.clientY > r.top + r.height / 2
						});
					},
					onDrop: (e) => {
						e.preventDefault();
						placed();
					},
					onDragEnd: () => {
						setDrag(null);
						setDrop(null);
					},
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: Merge_module_default.grip,
							title: "Drag to reorder",
							"aria-hidden": true,
							children: "⋮⋮"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: Merge_module_default.n,
							children: i + 1
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
							type: "button",
							className: Merge_module_default.thumb,
							"aria-label": `Show video ${i + 1}`,
							onClick: () => setShown(c.id),
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
								src: c.thumb,
								alt: "",
								draggable: false
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: Merge_module_default.name,
							title: nameOf(c),
							children: [c.prompt_alias ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.AliasText, { alias: c.prompt_alias }) : nameOf(c), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
								className: Merge_module_default.muted,
								children: [length(c) != null ? secs(length(c)) : "", ranges[c.id] ? " · trimmed" : ""]
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "▲",
							label: "Move earlier",
							tip: false,
							size: 24,
							disabled: i === 0,
							onClick: () => move(c.id, i - 1)
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "▼",
							label: "Move later",
							tip: false,
							size: 24,
							disabled: i === order.length - 1,
							onClick: () => move(c.id, i + 1)
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "details",
							label: "Show and trim",
							size: 26,
							iconSize: 16,
							onClick: () => setShown(c.id)
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.IconButton, {
							icon: "×",
							label: "Leave out",
							size: 24,
							disabled: order.length <= 2,
							onClick: () => {
								setOrder((o) => o.filter((x) => x.id !== c.id));
								if (shown === c.id) setShown(order.find((x) => x.id !== c.id).id);
							}
						})
					]
				}, c.id))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Shown, {
				card,
				range: ranges[card.id] ?? null,
				onTiming: (t) => setTiming((m) => m[card.id]?.count === t.count && m[card.id]?.fps === t.fps ? m : {
					...m,
					[card.id]: t
				}),
				onRange: (r) => setRanges((m) => {
					const n = { ...m };
					if (r) n[card.id] = r;
					else delete n[card.id];
					return n;
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Merge_module_default.foot,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Text, {
						size: "sm",
						c: "dimmed",
						children: [
							order.length,
							" videos · ",
							secs(total),
							" · ",
							order[0].width,
							"×",
							order[0].height,
							", as the first video"
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { style: { flex: 1 } }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
						className: Merge_module_default.fit,
						title: "A video of another size than the first",
						"data-off": !sized || void 0,
						children: ["Other sizes", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Segmented, {
							size: "xs",
							value: fit,
							disabled: !sized,
							onChange: setFit,
							data: [["crop", "Crop"], ["bars", "Bars"]]
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						onClick: onClose,
						disabled: busy,
						children: "Cancel"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import__given_comfyshelf.Button, {
						tone: "primary",
						loading: busy,
						onClick: merge,
						children: [
							"Merge ",
							order.length,
							" videos"
						]
					})
				]
			})
		]
	});
}
function MergeWindow() {
	const cards = useMerge((m) => m.cards), close = () => useMerge.setState({ cards: null });
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Dialog, {
		opened: !!cards,
		onClose: close,
		size: 1100,
		title: "Merge videos",
		children: cards && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Merge, {
			cards,
			onClose: close
		}, cards.map((c) => c.id).join())
	});
}
// ../extensions/merge/page/index.tsx
var videosOf = (cards) => cards.filter((c) => !c.making && (0, import__given_comfyshelf.isVideo)(c.path));
var windows = [{
	name: "Merge videos",
	order: 31,
	View: MergeWindow
}];
var imageMenu = [{
	id: "merge",
	label: "Merge videos",
	order: 20,
	entry: (it, picked) => {
		const videos = picked.includes(it) && (0, import__given_comfyshelf.isVideo)(it.path) ? videosOf(picked) : [];
		return videos.length > 1 ? {
			label: `Merge these ${videos.length}...`,
			title: "One video after another",
			run: () => open(videos)
		} : null;
	},
	button: (picked) => {
		const videos = videosOf(picked);
		return videos.length > 1 ? {
			label: `Merge ${videos.length} videos...`,
			run: () => open(videos)
		} : null;
	}
}];
export { imageMenu, windows };
