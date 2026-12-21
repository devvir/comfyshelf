// A PNG written from pixels as they are (RGBA, 8 bits each). A canvas cannot do this for a picture with transparent
// parts: it keeps colours multiplied by their alpha, so what is under a fully transparent pixel is lost (black). A
// mask painted on a picture is exactly that: the picture, transparent where painted, its colours still there for the
// model that draws the part again.

const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function crc(bytes: Uint8Array): number { let c = 0xffffffff; for (const b of bytes) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }

function chunk(type: string, data: Uint8Array): Uint8Array {
  const out = new Uint8Array(12 + data.length), v = new DataView(out.buffer);
  v.setUint32(0, data.length);
  for (let i = 0; i < 4; i++) out[4 + i] = type.charCodeAt(i);
  out.set(data, 8);
  v.setUint32(8 + data.length, crc(out.subarray(4, 8 + data.length)));
  return out;
}

/** The pixels (RGBA, row by row) as a PNG file. */
export async function png(rgba: Uint8ClampedArray | Uint8Array, width: number, height: number): Promise<Blob> {
  const raw = new Uint8Array(height * (1 + width * 4));  // each row: its filter (0: none), then its pixels
  for (let y = 0; y < height; y++) raw.set(rgba.subarray(y * width * 4, (y + 1) * width * 4), y * (1 + width * 4) + 1);
  const packed = new Uint8Array(await new Response(new Blob([raw as BlobPart]).stream().pipeThrough(new CompressionStream('deflate'))).arrayBuffer());
  const head = new Uint8Array(13), v = new DataView(head.buffer);
  v.setUint32(0, width); v.setUint32(4, height); head[8] = 8; head[9] = 6;  // 8 bits, RGBA
  return new Blob([new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', packed), chunk('IEND', new Uint8Array(0))] as BlobPart[], { type: 'image/png' });
}

/** A picture's pixels as its file has them (RGBA), colours under transparent parts included: read through WebGL,
 *  which can be told not to multiply them by their alpha (a 2D canvas always does). null: not possible here. */
export async function pixels(file: Blob): Promise<{ data: Uint8Array; width: number; height: number } | null> {
  try {
    const bmp = await createImageBitmap(file, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    const c = new OffscreenCanvas(bmp.width, bmp.height), gl = c.getContext('webgl2', { premultipliedAlpha: false });
    if (!gl) return null;
    const tex = gl.createTexture(), fb = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, bmp);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) return null;
    const data = new Uint8Array(bmp.width * bmp.height * 4);
    gl.readPixels(0, 0, bmp.width, bmp.height, gl.RGBA, gl.UNSIGNED_BYTE, data);
    return { data, width: bmp.width, height: bmp.height };
  } catch { return null; }
}
