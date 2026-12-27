// Built from page/ (npm run extensions in web/). Change that, not this.
import { require__given_comfyshelf, require__given_react, require_jsx_runtime } from "./shared-BWZ3Ozjj.js";
import { AmbientLight, Box3, Color, DirectionalLight, GLTFLoader, MeshStandardMaterial, OrbitControls, PMREMGenerator, PerspectiveCamera, RoomEnvironment, SRGBColorSpace, Scene, Sphere, Vector3, WebGLRenderer } from "./packages-Zqb4CtZY.js";
// ../extensions/models3d/page/Turned.module.css
var import__given_react = require__given_react();
var import__given_comfyshelf = require__given_comfyshelf();
var Turned_module_default = {
	box: "models3d_box",
	canvas: "models3d_canvas",
	still: "models3d_still",
	note: "models3d_note",
	bar: "models3d_bar"
};
// ../extensions/models3d/page/Turned.tsx
var import_jsx_runtime = require_jsx_runtime();
var TURN = 35;
var TILT = 18;
function stage(box, label, file, said) {
	const canvas = document.createElement("canvas");
	canvas.className = Turned_module_default.canvas;
	canvas.hidden = true;
	canvas.setAttribute("role", "img");
	canvas.setAttribute("aria-label", label);
	box.prepend(canvas);
	const renderer = new WebGLRenderer({
		canvas,
		antialias: true,
		alpha: true
	});
	renderer.outputColorSpace = SRGBColorSpace;
	renderer.toneMapping = 7;
	renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
	const scene = new Scene(), camera = new PerspectiveCamera(35, 1, .01, 100);
	const room = new PMREMGenerator(renderer), lit = room.fromScene(new RoomEnvironment(), .04).texture;
	scene.environment = lit;
	scene.environmentIntensity = .75;
	const sun = new DirectionalLight(0xffffff, .9);
	scene.add(new AmbientLight(0xffffff, .1), sun);
	const controls = new OrbitControls(camera, canvas);
	controls.enableDamping = false;
	controls.autoRotateSpeed = 3;
	let closed = false, asked = 0, turning = 0, model = null, look = "own", away = 3;
	const own = /* @__PURE__ */ new Map();
	const plain = new MeshStandardMaterial({
		color: new Color(0xb9bcc2),
		roughness: .75,
		metalness: 0
	});
	const lines = new MeshStandardMaterial({
		color: new Color(0x9fb4d0),
		roughness: 1,
		metalness: 0,
		wireframe: true
	});
	const draw = () => {
		asked = 0;
		if (closed) return;
		sun.position.copy(camera.position).add(new Vector3(1, 2, .5));
		renderer.render(scene, camera);
		box.dataset.drawn = String(Number(box.dataset.drawn ?? 0) + 1);
	};
	const ask = () => {
		if (!asked && !closed) asked = requestAnimationFrame(draw);
	};
	const fit = () => {
		const w = box.clientWidth, h = box.clientHeight;
		if (!w || !h) return;
		renderer.setSize(w, h, false);
		camera.aspect = w / h;
		camera.updateProjectionMatrix();
		ask();
	};
	const home = () => {
		const a = TURN * Math.PI / 180, b = TILT * Math.PI / 180;
		const wide = Math.min(1, camera.aspect);
		away = 1.15 / Math.sin(camera.fov * Math.PI / 360) / wide;
		camera.position.set(Math.sin(a) * Math.cos(b) * away, Math.sin(b) * away, Math.cos(a) * Math.cos(b) * away);
		controls.target.set(0, 0, 0);
		controls.minDistance = away * .08;
		controls.maxDistance = away * 4;
		controls.update();
		ask();
	};
	const tick = () => {
		turning = 0;
		if (closed || !controls.autoRotate) return;
		controls.update();
		draw();
		turning = requestAnimationFrame(tick);
	};
	controls.addEventListener("change", ask);
	const sized = new ResizeObserver(fit);
	sized.observe(box);
	new GLTFLoader().load(file, (got) => {
		if (closed) return;
		const all = got.scene, ball = new Box3().setFromObject(all).getBoundingSphere(new Sphere());
		if (!Number.isFinite(ball.radius) || ball.radius <= 0) return said.failed("The file has no surface to show.");
		all.position.sub(ball.center).multiplyScalar(1 / ball.radius);
		all.scale.multiplyScalar(1 / ball.radius);
		let triangles = 0;
		all.traverse((o) => {
			const m = o;
			if (!m.isMesh) return;
			own.set(m, m.material);
			const g = m.geometry;
			triangles += Math.floor((g.index ? g.index.count : g.attributes.position?.count ?? 0) / 3);
			if (!g.attributes.normal) g.computeVertexNormals();
		});
		model = all;
		scene.add(all);
		fit();
		home();
		set(look);
		canvas.hidden = false;
		said.ready(triangles);
	}, (e) => {
		if (e.lengthComputable && e.total) said.part(e.loaded / e.total);
	}, (e) => {
		if (!closed) said.failed(e instanceof Error ? e.message : "The file could not be read.");
	});
	const set = (l) => {
		look = l;
		for (const [m, mine] of own) m.material = l === "own" ? mine : l === "plain" ? plain : lines;
		ask();
	};
	return {
		look: set,
		spin(on) {
			controls.autoRotate = on;
			if (on && !turning) turning = requestAnimationFrame(tick);
		},
		home,
		close() {
			closed = true;
			cancelAnimationFrame(asked);
			cancelAnimationFrame(turning);
			sized.disconnect();
			controls.dispose();
			model?.traverse((o) => {
				const m = o;
				if (m.isMesh) m.geometry.dispose();
			});
			for (const mine of own.values()) for (const m of Array.isArray(mine) ? mine : [mine]) {
				for (const v of Object.values(m)) if (v?.isTexture) v.dispose();
				m.dispose();
			}
			plain.dispose();
			lines.dispose();
			lit.dispose();
			room.dispose();
			renderer.dispose();
			renderer.forceContextLoss();
			canvas.remove();
		}
	};
}
/** Whether this browser draws 3D at all: one that gives a drawing surface and then cannot use it (no graphics card it may use) does not. */
var canDraw = () => {
	try {
		const gl = document.createElement("canvas").getContext("webgl2");
		const can = !!gl && !gl.isContextLost() && !!gl.getShaderPrecisionFormat(gl.VERTEX_SHADER, gl.HIGH_FLOAT);
		gl?.getExtension("WEBGL_lose_context")?.loseContext();
		return can;
	} catch {
		return false;
	}
};
function Turned({ file, thumb, alt }) {
	const box = (0, import__given_react.useRef)(null), shown = (0, import__given_react.useRef)(null);
	const [state, setState] = (0, import__given_react.useState)({});
	const [look, setLook] = (0, import__given_react.useState)("own"), [spin, setSpin] = (0, import__given_react.useState)(false);
	const can = (0, import__given_react.useState)(canDraw)[0];
	(0, import__given_react.useEffect)(() => {
		if (!can || !box.current) return;
		setState({});
		setLook("own");
		setSpin(false);
		let st = null;
		try {
			st = stage(box.current, `${alt}. Drag to turn it.`, file, {
				ready: (n) => setState({ ready: n }),
				part: (p) => setState((x) => x.ready != null || x.failed ? x : { part: p }),
				failed: (why) => setState({ failed: why })
			});
		} catch (e) {
			setState({ failed: e instanceof Error ? e.message : String(e) });
		}
		shown.current = st;
		return () => {
			shown.current = null;
			st?.close();
		};
	}, [
		file,
		can,
		alt
	]);
	const ready = state.ready != null, problem = !can ? "This browser cannot show 3D models. This is a picture of the model." : state.failed ? `The model could not be shown. ${state.failed}` : null;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		ref: box,
		className: Turned_module_default.box,
		"data-model": true,
		"data-ready": ready || void 0,
		"data-triangles": state.ready,
		children: [
			!ready && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
				className: Turned_module_default.still,
				src: thumb,
				alt,
				draggable: false
			}),
			!ready && !problem && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: Turned_module_default.note,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, { children: state.part != null ? `Loading the model… ${Math.round(state.part * 100)}%` : "Loading the model…" })
			}),
			problem && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: Turned_module_default.note,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Hint, {
					tone: "error",
					children: problem
				})
			}),
			ready && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: Turned_module_default.bar,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Segmented, {
						size: "xs",
						"aria-label": "Surface",
						value: look,
						onChange: (l) => {
							setLook(l);
							shown.current?.look(l);
						},
						data: [
							["own", "Textured"],
							["plain", "Plain"],
							["lines", "Wireframe"]
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "xs",
						"aria-pressed": spin,
						tone: spin ? "primary" : "default",
						title: "Turn the model slowly",
						onClick: () => {
							setSpin(!spin);
							shown.current?.spin(!spin);
						},
						children: "Turn"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(import__given_comfyshelf.Button, {
						size: "xs",
						title: "See it as at first",
						onClick: () => shown.current?.home(),
						children: "Reset view"
					})
				]
			})
		]
	});
}
export { Turned as default };
