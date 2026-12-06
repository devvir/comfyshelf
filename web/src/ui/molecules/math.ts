// A typed number may be a sum, as in ComfyUI ("512*2", "1/3", "(4+4)^2"): + - * / % ^ and brackets. Anything
// else is not a number (undefined).
export function evaluate(text: string): number | undefined {
  const s = text.replace(/\s+/g, '');
  if (!s) return undefined;
  let i = 0;
  const num = (): number | undefined => {
    const m = /^\d*\.?\d+(?:e[+-]?\d+)?/i.exec(s.slice(i));
    if (!m) return undefined;
    i += m[0].length;
    return Number(m[0]);
  };
  const unary = (): number | undefined => {
    if (s[i] === '-') { i++; const v = unary(); return v === undefined ? v : -v; }
    if (s[i] === '+') { i++; return unary(); }
    if (s[i] === '(') { i++; const v = sum(); if (s[i] !== ')') return undefined; i++; return v; }
    return num();
  };
  const power = (): number | undefined => {
    const b = unary();
    if (b === undefined || s[i] !== '^') return b;
    i++;
    const e = power();
    return e === undefined ? e : b ** e;
  };
  const product = (): number | undefined => {
    let v = power();
    while (v !== undefined && (s[i] === '*' || s[i] === '/' || s[i] === '%')) {
      const op = s[i++], r = power();
      if (r === undefined) return undefined;
      v = op === '*' ? v * r : op === '/' ? v / r : v % r;
    }
    return v;
  };
  const sum = (): number | undefined => {
    let v = product();
    while (v !== undefined && (s[i] === '+' || s[i] === '-')) {
      const op = s[i++], r = product();
      if (r === undefined) return undefined;
      v = op === '+' ? v + r : v - r;
    }
    return v;
  };
  const v = sum();
  return v !== undefined && i === s.length && Number.isFinite(v) ? v : undefined;
}
