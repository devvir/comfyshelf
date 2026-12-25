// What a window waits for after asking the builder for something: that task's own end, and nodes read after it.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { client } from '../../../api/client';
import { freshCanvasNodes, canvasNodes, queryClient } from '../../../api/queries';
import { stageOf } from '../builds';

afterEach(() => { vi.restoreAllMocks(); queryClient.clear(); });

describe('the stage of a task asked for', () => {
  const ended = (started: number, ok = true) => ({ running: false, ok, started });
  it('is not the one before, however that ended', () => {
    expect(stageOf(ended(1), 1)).toBe('running');
    expect(stageOf(ended(1, false), 1)).toBe('running');
    expect(stageOf(ended(1), undefined)).toBe('running');  // asked for just now
  });
  it('follows the task itself', () => {
    expect(stageOf({ running: true, ok: null, started: 2 }, 1)).toBe('running');
    expect(stageOf(ended(2), 1)).toBe('done');
    expect(stageOf(ended(2, false), null)).toBe('failed');
  });
});

it('nodes read again are asked for after what was already on its way', async () => {
  const answers: ((nodes: string[]) => void)[] = [];
  vi.spyOn(client, 'GET').mockImplementation((() => new Promise(done => answers.push(nodes =>
    done({ data: { nodes: Object.fromEntries(nodes.map(n => [n, {}])), widgets: {} }, response: new Response() })))) as never);
  const before = canvasNodes(), after = freshCanvasNodes();
  await vi.waitFor(() => expect(answers.length).toBe(1));
  answers[0](['Old']);
  await vi.waitFor(() => expect(answers.length).toBe(2));
  answers[1](['Old', 'New']);
  expect(Object.keys((await before).nodes)).toEqual(['Old']);
  expect(Object.keys((await after).nodes)).toEqual(['Old', 'New']);
});
