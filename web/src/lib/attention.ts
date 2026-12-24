// Ctrl+Up / Ctrl+Down in a prompt, as ComfyUI: the selected words (or the word at the cursor) weigh more or less,
// written "(words:1.1)". A weight back at 1 takes the brackets off.
export type Weighed = { text: string; start: number; end: number };

const STEP = 0.05;
const edge = /[\s,():]/;

export function weigh(text: string, start: number, end: number, up: boolean): Weighed {
  if (start === end) {  // no selection: the word at the cursor
    while (start > 0 && !edge.test(text[start - 1])) start--;
    while (end < text.length && !edge.test(text[end])) end++;
  }
  while (start < end && /\s/.test(text[start])) start++;
  while (end > start && /\s/.test(text[end - 1])) end--;
  if (start === end) return { text, start, end };
  const before = text.slice(0, start), sel = text.slice(start, end), after = text.slice(end);
  const has = /^:(-?\d*\.?\d+)\)/.exec(after), wrapped = before.endsWith('(') && has;
  const w = Math.round(((wrapped ? Number(has![1]) : 1) + (up ? STEP : -STEP)) * 100) / 100;
  const rest = wrapped ? after.slice(has![0].length) : after, head = wrapped ? before.slice(0, -1) : before;
  if (w === 1) return { text: head + sel + rest, start: head.length, end: head.length + sel.length };
  return { text: `${head}(${sel}:${w})${rest}`, start: head.length + 1, end: head.length + 1 + sel.length };
}
