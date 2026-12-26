// What ComfyShelf's server sends: generated from its routes (app/schemas.py; npm run api), named here.
import type { components } from './schema';

type S = components['schemas'];

export type Lora = S['Lora'];
/** An image as the gallery lists it. */
export type Card = S['Card'];
/** One image with everything (the side panel). */
export type ImageDetail = S['ImageDetail'];
export type ImagesPage = S['ImagesPage'];
export type PromptItem = S['PromptItem'];
export type FacetItem = S['FacetItem'];
export type Facet<T = FacetItem> = { items: T[]; total: number };
export type Facets = S['Facets'];
export type NavPrompt = S['NavPrompt'];
export type JobState = S['JobState'];
export type LiveProgress = S['LiveProgress'];
export type LiveTask = S['LiveTask'];
export type ComfyStatus = S['ComfyStatus'];
export type TaskDetail = S['TaskDetail'];
export type Pref = S['Pref'];
export type WorkerState = S['WorkerState'];

// New task
export type GenSetting = S['GenSetting'];
export type GenLora = S['GenLora'];
export type ModelGroup = S['ModelGroup'];
export type GenTemplate = S['GenTemplate'];
export type GenPlan = S['GenPlan'];
/** What a request for jobs is answered, whatever makes them. */
export type Queued = S['Queued'];
export type GenIn = S['GenIn'];

// Enhance
export type Missing = S['Missing'];
export type EnhanceStep = S['EnhanceStep'];
export type EnhanceInfo = S['EnhanceInfo'];
export type Applicable = S['Applicable'];
export type Fact = S['Fact'];
export type ApplySetting = S['ApplySetting'];
export type ApplySettings = S['ApplySettings'];
/** A script of several scenes (app/films.py). */
export type Film = S['Film'];
export type FilmScene = S['FilmScene'];
export type PrefLora = S['PrefLora'];
export type EnhanceSampling = S['EnhanceSampling'];
export type ComfyOptions = S['ComfyOptions'];
export type AutoPreview = S['AutoPreview'];

// Queue
export type QueueJob = S['QueueJob'];
export type QueueData = S['QueueData'];

// Models, workflows, prompts
export type ModelFile = S['ModelFile'];
export type Models = S['Models'];
export type WorkflowMissing = S['WorkflowMissing'];
export type ShelfWorkflow = S['ShelfWorkflow'];
export type FamilyWorkflows = S['FamilyWorkflows'];
export type WorkflowsOverview = S['WorkflowsOverview'];
export type WorkflowFile = S['WorkflowFile'];
export type VideoMenuEntry = S['VideoMenuEntry'];
export type PromptRow = S['PromptRow'];
export type InspectInfo = S['InspectInfo'];
export type InspectChecker = S['InspectChecker'];
export type InspectOption = S['InspectOption'];
export type Inspection = S['Inspection'];
