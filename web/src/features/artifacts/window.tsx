import type { WindowDef } from '../../app/windows';
import { useShownArtifact } from './artifacts';
import { ArtifactWindow } from './ArtifactWindow';

export const window: WindowDef = { name: 'Artifact', order: 28, View: ArtifactWindow, close: () => useShownArtifact.setState({ id: null }) };
