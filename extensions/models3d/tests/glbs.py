"""GLB files to test with, written the way ComfyUI writes its own (comfy_extras/nodes_save_3d.py)."""
import io
import json
import struct


def box(extras: dict | None = None, textured: bool = True) -> bytes:
    """A box of 8 points and 12 triangles: with a chequered texture, or with a colour at each point."""
    import numpy as np
    from PIL import Image
    v = np.array([[x, y, z] for x in (-1, 1) for y in (-.6, .6) for z in (-.4, .4)], np.float32)
    f = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]], np.uint32)
    buf, views, acc = io.BytesIO(), [], []

    def put(data: bytes) -> int:
        buf.write(b"\0" * (-buf.tell() % 4))
        views.append({"buffer": 0, "byteOffset": buf.tell(), "byteLength": len(data)})
        buf.write(data)
        return len(views) - 1

    def numbers(arr, kind: str, component: int) -> int:
        acc.append({"bufferView": put(arr.tobytes()), "componentType": component, "count": len(arr), "type": kind})
        return len(acc) - 1

    prim = {"attributes": {"POSITION": numbers(v, "VEC3", 5126)}, "indices": numbers(f.reshape(-1), "SCALAR", 5125)}
    g = {"asset": {"version": "2.0", "generator": "ComfyUI"}, "accessors": acc, "meshes": [{"primitives": [prim]}], "nodes": [{"mesh": 0}],
         "scenes": [{"nodes": [0]}], "scene": 0}
    if textured:
        prim["attributes"]["TEXCOORD_0"] = numbers(((v[:, :2] + 1) / 2).astype(np.float32), "VEC2", 5126)
        im = Image.new("RGB", (64, 64))
        im.putdata([(255, 200, 40) if (x // 8 + y // 8) % 2 else (40, 90, 220) for y in range(64) for x in range(64)])
        png = io.BytesIO()
        im.save(png, "PNG")
        g["images"] = [{"bufferView": put(png.getvalue()), "mimeType": "image/png"}]
        g["textures"] = [{"source": 0}]
        g["materials"] = [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "baseColorFactor": [1, 1, 1, 1]}}]
        prim["material"] = 0
    else:
        prim["attributes"]["COLOR_0"] = numbers(((v + 1) / 2).astype(np.float32), "VEC3", 5126)
    if extras:
        g["asset"]["extras"] = extras
    g["bufferViews"] = views
    data = buf.getvalue() + b"\0" * (-buf.tell() % 4)
    g["buffers"] = [{"byteLength": len(data)}]
    text = json.dumps(g).encode()
    text += b" " * (-len(text) % 4)
    return b"".join([struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(data)), struct.pack("<II", len(text), 0x4E4F534A), text,
                     struct.pack("<II", len(data), 0x004E4942), data])
