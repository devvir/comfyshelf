// Many small actions of one kind, one request at a time. An action goes to the server at once when none of its kind is
// on its way; those made meanwhile wait for it and then go as one. So fifty images deleted one by one while the server
// is busy are two requests and two messages, not fifty of each, and they never take up the browser's few connections.

/** send: makes the request for several items. done: once for each request, with all of its items and the answer (the
 *  message about it). The returned function sends its items, alone or with others, and resolves with the answer. */
export function together<T, R>(send: (items: T[]) => Promise<R>, done: (items: T[], answer: R) => void): (items: T[]) => Promise<R> {
  let busy = false;
  let next: { items: T[]; answer: Promise<R>; go: () => void } | null = null;
  const run = async (items: T[]): Promise<R> => {
    busy = true;
    try {
      const answer = await send(items);
      done(items, answer);
      return answer;
    } finally {
      busy = false;
      const then = next;
      next = null;
      then?.go();
    }
  };
  return items => {
    if (!busy) return run(items);
    if (!next) {
      const mine: T[] = [];
      let go = () => {};
      const answer = new Promise<void>(r => { go = r; }).then(() => run(mine));
      next = { items: mine, answer, go: () => { busy = true; go(); } };
    }
    next.items.push(...items);
    return next.answer;
  };
}
