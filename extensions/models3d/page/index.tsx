// 3D models in the gallery: how one is named and shown (a view that can be turned), what it is made of in the side
// panel, and a picture's way to a 3D model of what it shows (New task, on the templates in ../templates).
import { lazy, Suspense } from 'react';
import { isPicture, kindOf, newTask, useServer, type Card, type ImageAction, type ImageDetail, type PageKind, type PanelSection } from 'comfyshelf';

const KIND = '3d';
const Turned = lazy(() => import('./Turned'));  // (with the 3D library: fetched when a model is first shown)

function View(p: { file: string; thumb: string; alt: string; full: boolean }) {
  const still = <img src={p.thumb} alt={p.alt} draggable={false} style={{ width: '100%', height: '100%', objectFit: 'contain' }} />;
  return <Suspense fallback={still}><Turned {...p} /></Suspense>;
}

export const kinds: PageKind[] = [{ id: KIND, one: '3D model', ext: ['.glb'], mark: '3D', View, from: { image: 'kind:i2m' } }];

export const imageMenu: ImageAction[] = [
  { id: 'model3d', label: 'Make a 3D model of it', order: 58,
    entry: (it, picked) => {
      if (it.making || !isPicture(it.path)) return null;
      const pictures = picked.includes(it) ? picked.filter(c => !c.making && isPicture(c.path)) : [it];
      return { label: pictures.length > 1 ? `Make ${pictures.length} 3D models...` : 'Make a 3D model...', title: 'A 3D model of what the picture shows', run: () => newTask(it, pictures, 'kind:i2m') };
    } },
];

/** What another extension may ask of this one (offered('models3d')): the view that turns a model, and New task
 *  opened to make a 3D model of pictures. */
export const offers = {
  View,
  make: (it: Card, picked: Card[] = [it]) => newTask(it, picked, 'kind:i2m'),
};

interface Facts { points: number; triangles: number; textures: number | null; colours: boolean }
const count = (n: number) => n.toLocaleString('en-US');

/** In the side panel of a 3D model: what it is made of. */
function Made({ d }: { d: ImageDetail }) {
  const { data, error } = useServer<Facts>(`/api/x/models3d/models/${d.id}`);
  if (error) return <span>{(error as Error).message}</span>;
  if (!data) return null;
  const colours = data.textures ? `Textures of ${data.textures} × ${data.textures} pixels` : data.colours ? 'A colour at each point' : 'No colours of its own';
  return <dl style={{ display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '2px 12px', margin: 0 }}>
    <dt>Triangles</dt><dd style={{ margin: 0 }}>{count(data.triangles)}</dd>
    <dt>Points</dt><dd style={{ margin: 0 }}>{count(data.points)}</dd>
    <dt>Colours</dt><dd style={{ margin: 0 }}>{colours}</dd>
  </dl>;
}
export const sections: PanelSection[] = [{ id: 'model3d', title: '3D model', order: 12, when: d => kindOf(d.path).id === KIND, View: Made }];
