// Built from page/ (npm run extensions in web/). Change that, not this.
document.head.appendChild(Object.assign(document.createElement('style'), { textContent: ".models3d_box{width:100%;min-width:0;height:100%;min-height:0;position:relative;overflow:hidden}.models3d_canvas{touch-action:none;cursor:grab;outline:none;width:100%;height:100%;display:block;position:absolute;inset:0}.models3d_canvas:active{cursor:grabbing}.models3d_canvas[hidden]{display:none}.models3d_still{object-fit:contain;width:100%;height:100%;position:absolute;inset:0}.models3d_note{pointer-events:none;justify-content:center;display:flex;position:absolute;bottom:12px;left:0;right:0}.models3d_note>*{background:color-mix(in srgb, var(--mantine-color-body) 80%, transparent);border-radius:4px;padding:2px 8px}.models3d_bar{align-items:center;gap:6px;max-width:calc(100% - 16px);display:flex;position:absolute;bottom:10px;left:50%;transform:translate(-50%)}\n/*$vite$:1*/" }));
import { require__given_comfyshelf, require__given_react, require_jsx_runtime } from "./chunks/shared-BWZ3Ozjj.js";
// ../extensions/models3d/page/index.tsx
var import__given_react = require__given_react();
var import__given_comfyshelf = require__given_comfyshelf();
var import_jsx_runtime = require_jsx_runtime();
var KIND = "3d";
var Turned = (0, import__given_react.lazy)(() => import("./chunks/Turned-9AQ49qzR.js"));
function View(p) {
	const still = /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
		src: p.thumb,
		alt: p.alt,
		draggable: false,
		style: {
			width: "100%",
			height: "100%",
			objectFit: "contain"
		}
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_react.Suspense, {
		fallback: still,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Turned, { ...p })
	});
}
var kinds = [{
	id: KIND,
	one: "3D model",
	ext: [".glb"],
	mark: "3D",
	View,
	from: { image: "kind:i2m" }
}];
var imageMenu = [{
	id: "model3d",
	label: "Make a 3D model of it",
	order: 58,
	entry: (it, picked) => {
		if (it.making || !(0, import__given_comfyshelf.isPicture)(it.path)) return null;
		const pictures = picked.includes(it) ? picked.filter((c) => !c.making && (0, import__given_comfyshelf.isPicture)(c.path)) : [it];
		return {
			label: pictures.length > 1 ? `Make ${pictures.length} 3D models...` : "Make a 3D model...",
			title: "A 3D model of what the picture shows",
			run: () => (0, import__given_comfyshelf.newTask)(it, pictures, "kind:i2m")
		};
	}
}];
/** What another extension may ask of this one (offered('models3d')): the view that turns a model, and New task
*  opened to make a 3D model of pictures. */
var offers = {
	View,
	make: (it, picked = [it]) => (0, import__given_comfyshelf.newTask)(it, picked, "kind:i2m")
};
var count = (n) => n.toLocaleString("en-US");
/** In the side panel of a 3D model: what it is made of. */
function Made({ d }) {
	const { data, error } = (0, import__given_comfyshelf.useServer)(`/api/x/models3d/models/${d.id}`);
	if (error) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: error.message });
	if (!data) return null;
	const colours = data.textures ? `Textures of ${data.textures} × ${data.textures} pixels` : data.colours ? "A colour at each point" : "No colours of its own";
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dl", {
		style: {
			display: "grid",
			gridTemplateColumns: "auto 1fr",
			gap: "2px 12px",
			margin: 0
		},
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Triangles" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
				style: { margin: 0 },
				children: count(data.triangles)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Points" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
				style: { margin: 0 },
				children: count(data.points)
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Colours" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
				style: { margin: 0 },
				children: colours
			})
		]
	});
}
var sections = [{
	id: "model3d",
	title: "3D model",
	order: 12,
	when: (d) => (0, import__given_comfyshelf.kindOf)(d.path).id === KIND,
	View: Made
}];
export { imageMenu, kinds, offers, sections };
