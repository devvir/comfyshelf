// The text a PNG carries (tEXt, and uncompressed iTXt): ComfyUI keeps the canvas in "workflow" and the job
// in "prompt".
export function pngText(buf: ArrayBuffer): Record<string, string> {
  const b = new Uint8Array(buf), dv = new DataView(buf), out: Record<string, string> = {};
  const sig = [137, 80, 78, 71, 13, 10, 26, 10];
  if (b.length < 8 || sig.some((x, i) => b[i] !== x)) throw new Error('not a PNG');
  const latin = new TextDecoder('latin1'), utf8 = new TextDecoder();
  for (let i = 8; i + 8 <= b.length;) {
    const len = dv.getUint32(i), type = latin.decode(b.subarray(i + 4, i + 8)), data = b.subarray(i + 8, i + 8 + len);
    if (type === 'tEXt') {
      const z = data.indexOf(0);
      if (z > 0) out[latin.decode(data.subarray(0, z))] = utf8.decode(data.subarray(z + 1));
    } else if (type === 'iTXt') {
      const z = data.indexOf(0);
      if (z > 0 && data[z + 1] === 0) {  // not compressed
        const lang = data.indexOf(0, z + 3), tkw = data.indexOf(0, lang + 1);
        if (lang > 0 && tkw > 0) out[latin.decode(data.subarray(0, z))] = utf8.decode(data.subarray(tkw + 1));
      }
    } else if (type === 'IEND') break;
    i += 12 + len;
  }
  return out;
}

/** A workflow file's content (JSON), or the workflow or job inside a PNG. */
export async function readWorkflowFile(f: File): Promise<Record<string, unknown>> {
  if (f.type === 'image/png' || /\.png$/i.test(f.name)) {
    const t = pngText(await f.arrayBuffer()), raw = t.workflow || t.prompt;
    if (!raw) throw new Error('this image has no workflow');
    const wf = JSON.parse(raw);
    return t.workflow && !wf?.nodes?.length && t.prompt ? JSON.parse(t.prompt) : wf;
  }
  return JSON.parse(await f.text());
}
