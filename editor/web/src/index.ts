/**
 * The video editor's page: the one component a host mounts, the host interface it is given, and a way to start a
 * project from media (for a host's "edit these videos"). Everything else in this package is its own business.
 */
export { VideoEditor, type VideoEditorProps } from './VideoEditor';
export type { EditorHost, EditorTheme, MediaKind } from './host';
export { startProject } from './start';
