// What ComfyShelf's server sends (app/routes/*).

export interface Lora { name: string; alias?: string | null; strength?: number | null }

/** An image as the gallery lists it. */
export interface Card {
  id: number; v: string; thumb: string; file: string; path: string;
  width: number | null; height: number | null;
  model: string | null; model_alias: string | null; loras: Lora[];
  seed: number | null; steps: number | null; cfg: number | null; sampler: string | null; scheduler: string | null;
  prompt_hash: string | null; prompt_alias: string | null;
  has_meta: number; parse_error: string | null;
  stars: number; auto: number | null; auto_state: string | null; family: string | null; family_label: string | null;
}

/** One image with everything (the side panel). */
export interface ImageDetail extends Card {
  positive: string | null; negative: string | null; sha256: string; size: number; full_path: string;
  denoise: number | null; made_at: number; aesthetic: number | null; match: number | null; graph_nodes: number;
  guidance: number | null; shift: number | null; target: string | null; auto_reason: string | null;
}

export interface ImagesPage { total: number; items: Card[] }

export interface PromptItem {
  value: string; alias?: string | null; label: string; count: number; members?: number;
  hashes?: string[]; text?: string; negative?: string;
  category?: boolean; children?: PromptItem[]; exact?: boolean;
}
export interface FacetItem { value: string | number; count: number; label?: string | null }
export interface Facet<T = FacetItem> { items: T[]; total: number }
export interface Facets {
  prompt: Facet<PromptItem>; model: Facet; lora: Facet; steps: Facet; cfg: Facet; seed: Facet;
  sampler: Facet; scheduler: Facet; stars: Facet; auto: Facet;
  unnamed: number; aliases: string[];
  counts: { total: number; with_meta: number; missing: number };
  scores: { done: number; of: number; status: string } | null;
}

export interface NavPrompt { hash: string; count: number; span: number; alias: string | null }

export interface JobState {
  name: string | null; auto: boolean; running: boolean; started: number | null; finished: number | null;
  done: number; total: number; error: string | null; log: string[];
  result: Record<string, any> | null;
}

export interface LiveProgress { value: number; max: number; node_title?: string; sec_per_step?: number; left?: number; frame?: number }
export interface LiveTask {
  prompt_id: string; running: boolean; ours: boolean; elapsed: number;
  prompt_alias?: string | null; prompt_hash?: string | null; positive?: string | null; model?: string | null;
  loras?: Lora[]; seed?: number | null; steps?: number | null; cfg?: number | null; sampler?: string | null;
  scheduler?: string | null; denoise?: number | null; size?: string | null;
}
export interface ComfyStatus {
  ok: boolean; error?: string; url?: string; running: number; pending: number; running_id: string | null;
  ours: number; failed_24h: number; task: LiveTask | null; live?: { connected: boolean; progress: LiveProgress | null };
}

export interface Pref {
  key: string; group: string; icon: string; section: string; needs: string; label: string; kind: string; default: any; hint: string;
  min: number | null; max: number | null; options: (number | [string, string])[]; value: any;
}

// ---------------------------------------------------------------- New task
export interface GenSetting { key: string; label: string; type: 'select' | 'int' | 'float'; value: any; options?: string[] }
export interface GenLora { key: string; label: string; on: boolean; file: string | null }
export interface ModelGroup { key: string; family: string; label: string; files: { file: string; label: string }[] }
export interface GenTemplate {
  image_id: number | null; thumb: string | null; task_id: string | null;
  source_family: string; family: string; family_label: string;
  model: string; models: ModelGroup[]; workflow: string; workflows: { name: string; error: string | null }[];
  missing: { file: string }[]; problem: string | null; warning: string | null;
  prompt: { kind: 'gl' | 'text'; editable: boolean; negative_used: boolean; positive: string; g: string; l: string; negative: string; hash: string };
  size: [number, number]; resizable: boolean; settings: GenSetting[]; loras: GenLora[];
  seed: number | null; seedable: boolean;
  comfy: { ok: boolean; error: string | null; url: string };
}
export interface GenPlan { send: number; seeds: number[]; exist: number; exist_seeds: number[]; queued: number; edits: string[]; images?: number; failed?: number; reasons?: string[] }
export interface GenResult { sent: number; skipped_existing: number; skipped_queued: number; not_sent: number; prompt_ids: string[]; error: string | null; failed?: number; reasons?: string[] }

// ---------------------------------------------------------------- Enhance
export interface Missing { name: string; url: string; where: string; optional?: string }
export interface EnhanceStep {
  step: 'face' | 'textures'; label: string; denoise: number; add: string; scale?: number; scales?: number[];
  detectors?: string[]; upscalers?: string[];
}
export interface EnhanceInfo {
  kind: 'face' | 'textures' | 'all'; label: string; image_id: number; thumb: string; size: [number, number]; seed: number | null;
  steps: EnhanceStep[]; missing: Missing[]; problem: string | null; comfy: { ok: boolean; error: string | null; url: string };
  model: string; models: string[]; loras: PrefLora[]; sampling: EnhanceSampling;
}
export interface PrefLora { name: string; strength: number }
export interface EnhanceSampling { sampler_name: string; scheduler: string; steps: number; cfg: number }
export interface ComfyOptions { checkpoints: string[]; samplers: string[]; schedulers: string[]; loras: string[]; upscalers: string[] }
export interface AutoPreview { of: number; passed: number; failed: { stars: number; aesthetic: number; match: number }; unscored: number }
export interface EnhanceResult { sent: number; exists: number; queued: number; failed: number; reasons: string[]; error: string | null; not_sent: number }

// ---------------------------------------------------------------- Queue
export interface QueueJob {
  id: string; pos?: number; group?: string; prompt_hash?: string | null; prompt_alias?: string | null; positive?: string | null;
  model?: string | null; loras?: Lora[]; size?: string | null; steps?: number | null; cfg?: number | null;
  sampler?: string | null; scheduler?: string | null; seed?: number | null; estimate?: number | null; starts?: number | null;
  dup_of?: string | null; made?: boolean; family_label?: string | null; denoise?: number | null; guidance?: number | null;
  shift?: number | null; source?: string; progress?: { value: number; max: number } | null; elapsed?: number; left?: number | null;
  status?: string; error?: string | null; seconds?: number | null; finished?: number | null;
}
export interface QueueData {
  running: QueueJob | null; pending: QueueJob[]; ids: string[]; total: number; shown: number; offset: number; limit: number;
  groups: { key: string; count: number; seconds: number | null; ids: string[] }[];
  dups: string[]; repeats: number; finished: QueueJob[]; done_at: number | null; unknown: number; now: number;
  unread: number; unread_sample: string | null; manager: boolean; paused: boolean | null;
}

// ---------------------------------------------------------------- Models, workflows, prompts
export interface ModelFile {
  file: string; kind?: string; loader?: string; family?: string | null; source?: string | null; images?: number;
  short: string; alias: string; note: string; used_by?: string[];
}
export interface Models {
  denoisers: { key: string; family: string; label: string; files: ModelFile[] }[];
  loras: { key: string; family: string; label: string; files: ModelFile[] }[];
  others: { kind: string; label: string; files: ModelFile[] }[];
  families: [string, string][];
}
export interface WorkflowMissing { kind: string; file: string; url: string | null; folder: string | null; node: string; key: string; have: string[] }
export interface ShelfWorkflow { name: string; path: string; error: string | null; kind: string | null; models: number; missing: WorkflowMissing[] }
export interface FamilyWorkflows {
  family: string; label: string; note: string; models: number;
  workflows?: ShelfWorkflow[]; loras?: { key: string; label: string; wanted: string; file: string | null; url: string | null; have: string[] }[];
  ready?: boolean; attention?: boolean; recipes?: string[]; get?: { file: string; folder: string; url: string | null };
}
export interface WorkflowsOverview { families: FamilyWorkflows[]; folder: string | null }
export interface WorkflowFile { path: string; family: string | null; label: string | null; error: string | null }
export interface PromptRow { hash: string; short: string; alias: string | null; text: string; negative: string; count: number; note: string }
