/**
 * Everything the page does to a project goes through here. Edits are sent one at a time, in order, each with the
 * revision it was made on; meanwhile the page shows them predicted (predict.ts). The server's answer replaces the
 * prediction; a refused edit is taken back with the server's reason.
 */
import { ApiError, Client, type EditData } from '../api/client';
import type { Job } from '../model';
import { predict } from './predict';
import type { Store } from './store';

type Step = { kind: 'edit'; edits: EditData[]; label?: string } | { kind: 'undo' } | { kind: 'redo' };

export class Actions {
  private queue: Step[] = [];
  private running = false;

  constructor(private readonly store: Store, private readonly client: Client) {}

  async open(projectId: string): Promise<void> {
    this.queue = [];
    this.store.set({ doc: null, shown: null, selection: { clips: [], transition: null }, playhead: 0, playing: false, message: null });
    const [caps, doc] = await Promise.all([this.store.get().caps ?? this.client.capabilities(), this.client.get(projectId)]);
    this.store.set({ caps, doc, shown: doc.project });
  }

  /** Applies edits as one step of the history. */
  edit(edits: EditData[], label?: string): void {
    this.push({ kind: 'edit', edits, label });
  }

  undo(): void {
    this.push({ kind: 'undo' });
  }

  redo(): void {
    this.push({ kind: 'redo' });
  }

  /** Takes in a newer revision made elsewhere (another tab), unless this page has edits on their way. */
  /** Another change on the server: an edit (a newer revision), or the same revision drawn otherwise (a new look). */
  async refresh(revision: number, look?: string): Promise<void> {
    const { doc } = this.store.get();
    const newer = !!doc && (revision > doc.revision || (revision === doc.revision && look !== undefined && look !== doc.look));
    if (!doc || !newer || this.queue.length || this.running) return;
    const fresh = await this.client.get(doc.project.id);
    if (!this.queue.length && !this.running) this.store.set({ doc: fresh, shown: fresh.project });
  }

  say(text: string, tone: 'info' | 'error' = 'info'): void {
    this.store.set({ message: { text, tone } });
  }

  track(job: Job): void {
    this.store.set((s) => ({ jobs: { ...s.jobs, [job.id]: job } }));
  }

  private push(step: Step): void {
    this.queue.push(step);
    this.store.set((s) => ({ sending: s.sending + 1, message: null, shown: step.kind === 'edit' && s.shown ? predict(s.shown, step.edits) : s.shown }));
    void this.run();
  }

  private pendingShown(): void {
    const { doc } = this.store.get();
    if (!doc) return;
    const shown = this.queue.reduce((p, s) => (s.kind === 'edit' ? predict(p, s.edits) : p), doc.project);
    this.store.set({ shown });
  }

  private async run(): Promise<void> {
    if (this.running) return;
    this.running = true;
    try {
      while (this.queue.length) {
        const step = this.queue[0];
        const { doc } = this.store.get();
        if (!doc) break;
        const id = doc.project.id;
        try {
          const next = step.kind === 'edit' ? await this.client.edit(id, step.edits, doc.revision, step.label)
            : step.kind === 'undo' ? await this.client.undo(id, doc.revision) : await this.client.redo(id, doc.revision);
          this.queue.shift();
          this.store.set({ doc: next });
        } catch (e) {
          this.queue.shift();
          if (e instanceof ApiError && e.status === 409 && e.current) {
            this.queue = [];  // what was built on the old project no longer applies
            this.store.set({ doc: e.current, message: { text: e.message, tone: 'error' } });
          } else {
            this.store.set({ message: { text: e instanceof Error ? e.message : String(e), tone: 'error' } });
          }
        }
        this.store.set((s) => ({ sending: Math.max(0, s.sending - 1) }));
        this.pendingShown();
      }
    } finally {
      this.running = false;
      this.store.set({ sending: this.queue.length });
    }
  }
}
