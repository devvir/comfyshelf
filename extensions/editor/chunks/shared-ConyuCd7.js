// Built from page/ (npm run extensions in web/). Change that, not this.
import { __commonJSMin } from "./rolldown-runtime-CIef-jNj.js";
// \0given:react.cjs
var require__given_react = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.React;
}));
// \0given:comfyshelf.cjs
var require__given_comfyshelf = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.app;
}));
// ../extensions/editor/page/picking.ts
var import__given_comfyshelf = require__given_comfyshelf();
var API = "/api/x/editor";
/** The editor's media ids for files of the gallery, in the order given (those it cannot read are left out). */
async function mediaFor(ids) {
	if (!ids.length) return [];
	const map = await (0, import__given_comfyshelf.call)("GET", `${API}/media?ids=${ids.join(",")}`);
	return ids.map((i) => map[String(i)]).filter(Boolean);
}
/** The editor's pickMedia: the gallery's videos or pictures, in a window. */
async function pickMedia(kind, many) {
	return mediaFor((await (0, import__given_comfyshelf.pick)({
		title: many ? "Add media" : "Choose media",
		kind: kind === "picture" ? "images" : kind === "video" ? "videos" : "all",
		many
	})).map((c) => c.id)).catch(() => []);
}
// \0given:react/jsx-runtime.cjs
var require_jsx_runtime = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.jsx;
}));
// ../extensions/editor/web/src/api/client.ts
/** A refused request: the status and the server's sentence; on a conflict, the project as it is now. */
var ApiError = class extends Error {
	status;
	current;
	constructor(status, message, current) {
		super(message);
		this.status = status;
		this.current = current;
	}
};
/** The editor's HTTP API (version 1), through the host's fetch. */
var Client = class {
	base;
	fetcher;
	constructor(host) {
		this.base = `${host.api}/v1`;
		this.fetcher = host.fetch ?? ((...a) => fetch(...a));
	}
	url(path) {
		return `${this.base}${path}`;
	}
	async call(method, path, body, signal) {
		const res = await this.fetcher(this.url(path), {
			method,
			headers: body === void 0 ? void 0 : { "Content-Type": "application/json" },
			body: body === void 0 ? void 0 : JSON.stringify(body),
			signal
		});
		if (res.status === 204) return void 0;
		const data = await res.json().catch(() => ({}));
		if (!res.ok) throw new ApiError(res.status, data.detail || `The editor answered ${res.status}.`, data.current);
		return data;
	}
	capabilities = () => this.call("GET", "/capabilities");
	projects = () => this.call("GET", "/projects");
	create = (body) => this.call("POST", "/projects", body);
	get = (id, signal) => this.call("GET", `/projects/${id}`, void 0, signal);
	remove = (id) => this.call("DELETE", `/projects/${id}`);
	edit = (id, edits, revision, label) => this.call("POST", `/projects/${id}/edits`, {
		edits,
		revision,
		label
	});
	undo = (id, revision) => this.call("POST", `/projects/${id}/undo`, { revision });
	redo = (id, revision) => this.call("POST", `/projects/${id}/redo`, { revision });
	exportVideo = (id, name) => this.call("POST", `/projects/${id}/export`, { name });
	saveFrame = (id, at) => this.call("POST", `/projects/${id}/frames`, { at });
	findShots = (id, clip, sensitivity) => this.call("POST", `/projects/${id}/shots`, {
		clip,
		sensitivity
	});
	job = (id) => this.call("GET", `/jobs/${id}`);
	cancel = (id) => this.call("POST", `/jobs/${id}/cancel`);
	facts = (media) => this.call("GET", `/media/facts?id=${encodeURIComponent(media)}`);
	peaks = (media, perSecond) => this.call("GET", `/media/peaks?id=${encodeURIComponent(media)}&per_second=${perSecond}`);
	sounds = () => this.call("GET", "/sounds");
	addSound = async (file) => {
		const res = await this.fetcher(this.url(`/sounds?name=${encodeURIComponent(file.name)}`), {
			method: "POST",
			headers: { "Content-Type": file.type || "application/octet-stream" },
			body: file
		});
		const data = await res.json().catch(() => ({}));
		if (!res.ok) throw new ApiError(res.status, data.detail || (res.status === 413 ? "This file is too large." : `The editor answered ${res.status}.`));
		return data;
	};
	removeSound = (media) => this.call("DELETE", `/sounds?id=${encodeURIComponent(media)}`);
	soundFile = (media) => this.url(`/sounds/file?id=${encodeURIComponent(media)}`);
	playlist = (id, width, revision, look) => this.url(`/projects/${id}/preview.m3u8?width=${width}&r=${revision}&l=${look}`);
	frame = (id, at, width, revision, look) => this.url(`/projects/${id}/frames/${at}.jpg?width=${width}&r=${revision}&l=${look}`);
	still = (media, at, width) => this.url(`/media/still?id=${encodeURIComponent(media)}&at=${at.toFixed(3)}&width=${width}`);
	events = () => this.url("/events");
};
export { API, ApiError, Client, mediaFor, pickMedia, require__given_comfyshelf, require__given_react, require_jsx_runtime };
