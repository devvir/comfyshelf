// Dragging onto ComfyUI's canvas: it fetches the URL dropped (text/uri-list) and opens what it serves.

export function dragToComfy(e: React.DragEvent | DragEvent, path: string) {
  e.dataTransfer?.setData('text/uri-list', new URL(path, location.origin).href);
}

/** A card's image, named as on disk (ComfyUI names the tab after the URL's file name; no ?v=). */
export const imageUrl = (id: number, path: string) => `/file/${id}/${encodeURIComponent(path.split(/[\\/]/).pop() || 'image.png')}`;

/** A ComfyUI job's workflow, named after its prompt's alias (else the id's start). */
export const jobWorkflowUrl = (id: string, name?: string | null) =>
  `/api/queue/${encodeURIComponent(id)}/workflow/${encodeURIComponent((name || id.slice(0, 8)).replace(/[\\/]/g, '-'))}.json`;
