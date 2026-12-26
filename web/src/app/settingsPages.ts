// Pages of the settings window beyond those prefs.py describes (each a page of fields): features with settings of
// their own (access: the password, other devices) export `settingsPages` from a settings.tsx, found here.
import type { ComponentType } from 'react';
import type { IconName } from '../ui';
import { byOrder, point } from '../lib/points';

export interface SettingsPageDef { key: string; label: string; icon: IconName; order: number; View: ComponentType; rootOnly?: boolean }

const found = import.meta.glob<{ settingsPages: SettingsPageDef[] }>('../features/*/settings.tsx', { eager: true });

export const settingsPages = point<SettingsPageDef>('settingsPages', Object.values(found).flatMap(m => m.settingsPages), byOrder);
