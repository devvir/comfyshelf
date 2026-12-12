// JSON text laid out on lines, as written: never parsed, so every value stays as the server wrote it (1.0 stays 1.0,
// which JSON.parse would make 1). For showing what was really sent, where such a difference can matter.
export function laidOut(text: string, indent = ' '): string {
  let out = '', depth = 0, inString = false, escaped = false;
  const line = () => '\n' + indent.repeat(depth);
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inString) {
      out += ch;
      if (escaped) escaped = false;
      else if (ch === '\\') escaped = true;
      else if (ch === '"') inString = false;
      continue;
    }
    if (ch === '"') { inString = true; out += ch; continue; }
    if (ch === ' ' || ch === '\n' || ch === '\r' || ch === '\t') continue;
    if (ch === '{' || ch === '[') {
      const close = ch === '{' ? '}' : ']';
      let j = i + 1;
      while (text[j] === ' ' || text[j] === '\n') j++;
      if (text[j] === close) { out += ch + close; i = j; continue; }  // empty: on one line
      depth++; out += ch + line(); continue;
    }
    if (ch === '}' || ch === ']') { depth--; out += line() + ch; continue; }
    if (ch === ',') { out += ',' + line(); continue; }
    if (ch === ':') { out += ': '; continue; }
    out += ch;
  }
  return out;
}
