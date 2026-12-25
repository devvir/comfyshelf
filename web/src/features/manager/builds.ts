// What a window waits for after it has asked the builder for something: the end of that task, not of one before it,
// and then the engine answering with what it brought.
import { useState } from 'react';
import { client, ok } from '../../api/client';
import { K } from '../../api/keys';
import { queryClient, useBuild } from '../../api/queries';
import type { components } from '../../api/schema';
import { onEvent, whileDown } from '../../lib/events';

type Build = components['schemas']['BuildState'];
export type Stage = 'running' | 'done' | 'failed';

/** How far the task asked for is: before is when the builder's task before it started. Until the builder's state is of
 * a later one, the task is only on its way: what the state says is how the one before ended. */
export const stageOf = (build: Pick<Build, 'running' | 'ok' | 'started'> | undefined, before: number | null | undefined): Stage =>
  before === undefined || !build || build.started === before || build.running ? 'running' : build.ok === false ? 'failed' : 'done';

/** One task of the builder's, asked for here. start(ask): asks for it; it throws what ask throws, and nothing is
 * followed then. stage: null when none was asked for. */
export function useBuildTask() {
  const { data: build } = useBuild();
  const [asked, setAsked] = useState<{ before?: number | null } | null>(null);
  const start = async (ask: () => Promise<unknown>) => {
    setAsked({});
    try {
      const { started } = await ok(client.GET('/api/manager/build'));
      await ask();
      setAsked({ before: started });
    } catch (e) { setAsked(null); throw e; }
    void queryClient.invalidateQueries({ queryKey: [K.build] });
  };
  return { build, stage: asked && stageOf(build, asked.before), start, forget: () => setAsked(null) };
}

/** look: now, and again each time the engine may answer other than it did (it is back, it was built, its nodes were
 * read again). Returns how to stop. */
export function asEngineAnswers(look: () => void): () => void {
  const stop = onEvent(['engine.back', 'engine.nodes', 'build.changed', 'stream.back'], look), asked = whileDown(look);
  look();
  return () => { stop(); asked(); };
}
