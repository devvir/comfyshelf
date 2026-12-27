// A 3D model, shown so it can be turned: dragged to turn it, the wheel or two fingers to come closer, the right button
// (or two fingers dragged) to move it. The picture is drawn again only when something changes, not all the time.
import { useEffect, useRef, useState } from 'react';
import { AmbientLight, Box3, Color, DirectionalLight, Mesh, MeshStandardMaterial, NeutralToneMapping, PerspectiveCamera, PMREMGenerator, Scene,
  Sphere, SRGBColorSpace, Vector3, WebGLRenderer, type Material, type Object3D, type Texture } from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { Button, Hint, Segmented } from 'comfyshelf';
import s from './Turned.module.css';

type Look = 'own' | 'plain' | 'lines';
const TURN = 35, TILT = 18;  // where it is first seen from, in degrees: as its card shows it (server/glb.py)

/** What is drawn, and how it is asked to change. One for each model shown. */
interface Stage {
  look(l: Look): void;
  spin(on: boolean): void;
  home(): void;
  close(): void;
}

function stage(box: HTMLDivElement, label: string, file: string, said: { ready: (triangles: number) => void; part: (done: number) => void; failed: (why: string) => void }): Stage {
  // a canvas of its own: one that has drawn 3D and let go of it cannot draw again
  const canvas = document.createElement('canvas');
  canvas.className = s.canvas;
  canvas.hidden = true;
  canvas.setAttribute('role', 'img');
  canvas.setAttribute('aria-label', label);
  box.prepend(canvas);
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = NeutralToneMapping;  // colours as the model has them, bright ones not burnt out
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  const scene = new Scene(), camera = new PerspectiveCamera(35, 1, 0.01, 100);
  const room = new PMREMGenerator(renderer), lit = room.fromScene(new RoomEnvironment(), 0.04).texture;  // soft light from every side, as in a room
  scene.environment = lit;
  scene.environmentIntensity = 0.75;
  const sun = new DirectionalLight(0xffffff, 0.9);
  scene.add(new AmbientLight(0xffffff, 0.1), sun);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = false;
  controls.autoRotateSpeed = 3;

  let closed = false, asked = 0, turning = 0, model: Object3D | null = null, look: Look = 'own', away = 3;
  const own = new Map<Mesh, Material | Material[]>();
  const plain = new MeshStandardMaterial({ color: new Color(0xb9bcc2), roughness: 0.75, metalness: 0 });
  const lines = new MeshStandardMaterial({ color: new Color(0x9fb4d0), roughness: 1, metalness: 0, wireframe: true });

  const draw = () => {
    asked = 0;
    if (closed) return;
    sun.position.copy(camera.position).add(new Vector3(1, 2, 0.5));  // the light comes from the eye's side, a little above
    renderer.render(scene, camera);
    box.dataset.drawn = String(Number(box.dataset.drawn ?? 0) + 1);
  };
  const ask = () => { if (!asked && !closed) asked = requestAnimationFrame(draw); };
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
    const wide = Math.min(1, camera.aspect);  // a narrow panel: farther, so the whole model is in sight
    away = 1.15 / Math.sin(camera.fov * Math.PI / 360) / wide;
    camera.position.set(Math.sin(a) * Math.cos(b) * away, Math.sin(b) * away, Math.cos(a) * Math.cos(b) * away);
    controls.target.set(0, 0, 0);
    controls.minDistance = away * 0.08;
    controls.maxDistance = away * 4;
    controls.update();
    ask();
  };
  const tick = () => { turning = 0; if (closed || !controls.autoRotate) return; controls.update(); draw(); turning = requestAnimationFrame(tick); };

  controls.addEventListener('change', ask);
  const sized = new ResizeObserver(fit);
  sized.observe(box);

  new GLTFLoader().load(file, got => {
    if (closed) return;
    const all = got.scene, size = new Box3().setFromObject(all), ball = size.getBoundingSphere(new Sphere());
    if (!Number.isFinite(ball.radius) || ball.radius <= 0) return said.failed('The file has no surface to show.');
    // inside a ball of radius 1 around the middle: every model is seen at the same size, whatever its own units
    all.position.sub(ball.center).multiplyScalar(1 / ball.radius);
    all.scale.multiplyScalar(1 / ball.radius);
    let triangles = 0;
    all.traverse(o => {
      const m = o as Mesh;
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
  }, e => { if (e.lengthComputable && e.total) said.part(e.loaded / e.total); },
  e => { if (!closed) said.failed(e instanceof Error ? e.message : 'The file could not be read.'); });

  const set = (l: Look) => {
    look = l;
    for (const [m, mine] of own) m.material = l === 'own' ? mine : l === 'plain' ? plain : lines;
    ask();
  };
  return {
    look: set,
    spin(on) { controls.autoRotate = on; if (on && !turning) turning = requestAnimationFrame(tick); },
    home,
    close() {
      closed = true;
      cancelAnimationFrame(asked); cancelAnimationFrame(turning);
      sized.disconnect();
      controls.dispose();
      model?.traverse(o => { const m = o as Mesh; if (m.isMesh) m.geometry.dispose(); });
      for (const mine of own.values()) for (const m of Array.isArray(mine) ? mine : [mine]) {
        for (const v of Object.values(m)) if ((v as Texture | null)?.isTexture) (v as Texture).dispose();
        m.dispose();
      }
      plain.dispose(); lines.dispose(); lit.dispose(); room.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
    },
  };
}

/** Whether this browser draws 3D at all: one that gives a drawing surface and then cannot use it (no graphics card it may use) does not. */
const canDraw = () => {
  try {
    const gl = document.createElement('canvas').getContext('webgl2');
    const can = !!gl && !gl.isContextLost() && !!gl.getShaderPrecisionFormat(gl.VERTEX_SHADER, gl.HIGH_FLOAT);
    gl?.getExtension('WEBGL_lose_context')?.loseContext();
    return can;
  } catch { return false; }
};

export default function Turned({ file, thumb, alt }: { file: string; thumb: string; alt: string; full: boolean }) {
  const box = useRef<HTMLDivElement>(null), shown = useRef<Stage | null>(null);
  const [state, setState] = useState<{ ready?: number; part?: number; failed?: string }>({});
  const [look, setLook] = useState<Look>('own'), [spin, setSpin] = useState(false);
  const can = useState(canDraw)[0];

  useEffect(() => {
    if (!can || !box.current) return;
    setState({}); setLook('own'); setSpin(false);
    let st: Stage | null = null;
    try {
      st = stage(box.current, `${alt}. Drag to turn it.`, file, { ready: n => setState({ ready: n }), part: p => setState(x => x.ready != null || x.failed ? x : { part: p }), failed: why => setState({ failed: why }) });
    } catch (e) { setState({ failed: e instanceof Error ? e.message : String(e) }); }
    shown.current = st;
    return () => { shown.current = null; st?.close(); };
  }, [file, can, alt]);

  const ready = state.ready != null, problem = !can ? 'This browser cannot show 3D models. This is a picture of the model.' : state.failed ? `The model could not be shown. ${state.failed}` : null;
  return <div ref={box} className={s.box} data-model data-ready={ready || undefined} data-triangles={state.ready}>
    {!ready && <img className={s.still} src={thumb} alt={alt} draggable={false} />}
    {!ready && !problem && <div className={s.note}><Hint>{state.part != null ? `Loading the model… ${Math.round(state.part * 100)}%` : 'Loading the model…'}</Hint></div>}
    {problem && <div className={s.note}><Hint tone="error">{problem}</Hint></div>}
    {ready && <div className={s.bar}>
      <Segmented<Look> size="xs" aria-label="Surface" value={look} onChange={l => { setLook(l); shown.current?.look(l); }}
        data={[['own', 'Textured'], ['plain', 'Plain'], ['lines', 'Wireframe']]} />
      <Button size="xs" aria-pressed={spin} tone={spin ? 'primary' : 'default'} title="Turn the model slowly" onClick={() => { setSpin(!spin); shown.current?.spin(!spin); }}>Turn</Button>
      <Button size="xs" title="See it as at first" onClick={() => shown.current?.home()}>Reset view</Button>
    </div>}
  </div>;
}
