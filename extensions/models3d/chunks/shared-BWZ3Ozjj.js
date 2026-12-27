// Built from page/ (npm run extensions in web/). Change that, not this.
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
// \0given:react/jsx-runtime.cjs
var require_jsx_runtime = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = window.ComfyShelf.jsx;
}));
export { require__given_comfyshelf, require__given_react, require_jsx_runtime };
