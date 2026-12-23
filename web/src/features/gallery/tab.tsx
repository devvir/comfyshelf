import type { TabDef } from '../../app/tabs';
import { GalleryPage } from './GalleryPage';

export const tab: TabDef = { id: 'gallery', label: 'Gallery', icon: 'gallery', order: 20, View: GalleryPage, place: 'gtab' };
