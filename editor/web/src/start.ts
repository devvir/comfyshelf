import { Client } from './api/client';
import type { EditorHost } from './host';

/** A new project with these media placed one after another; resolves to its id. */
export async function startProject(host: EditorHost, sources: string[], name = 'Untitled'): Promise<string> {
  const doc = await new Client(host).create({ name, sources });
  return doc.project.id;
}
