"""A GLB file read without any 3D library: what it carries, what it is made of, and a picture of it.

A GLB is a glTF 2.0 file in one piece: a JSON text that describes the model, then the numbers (points, triangles,
textures) as bytes. ComfyUI writes its 3D models this way, with the workflow in the JSON (asset.extras)."""
from __future__ import annotations

import base64
import io
import json
import math
import struct
from pathlib import Path

MAGIC, JSON_CHUNK, BIN_CHUNK = b"glTF", 0x4E4F534A, 0x004E4942
MOST_JSON = 64 * 1024 * 1024
SIDE = 1024           # the picture's side, in pixels
SAMPLES = 1_600_000   # the points the surface is drawn with
BACK = (27, 31, 38)   # behind the model
UNREAD = ("KHR_draco_mesh_compression", "EXT_meshopt_compression")  # its numbers are packed in a way only a 3D library reads

_TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def described(path: Path) -> dict:
    """The file's JSON text. OSError: not a GLB that can be read."""
    with open(path, "rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != MAGIC:
            raise OSError(f"{path.name} is not a GLB file.")
        size, kind = struct.unpack("<II", head[12:20])
        if kind != JSON_CHUNK or size > MOST_JSON:
            raise OSError(f"{path.name} is not a GLB file ComfyShelf can read.")
        try:
            got = json.loads(f.read(size))
        except ValueError:
            raise OSError(f"{path.name} is damaged.") from None
    if not isinstance(got, dict):
        raise OSError(f"{path.name} is damaged.")
    return got


def carried(path: Path) -> dict[str, str]:
    """What the file carries by name (prompt, workflow, comfyshelf...), as ComfyUI wrote it in."""
    extras = (described(path).get("asset") or {}).get("extras")
    return {k: v for k, v in extras.items() if isinstance(v, str)} if isinstance(extras, dict) else {}


def facts(path: Path) -> dict:
    """What the model is made of: {points, triangles, textures: the largest one's side in pixels or None, colours:
    whether its points are coloured}."""
    d = described(path)
    acc = d.get("accessors") or []
    count = lambda i: acc[i].get("count", 0) if isinstance(i, int) and 0 <= i < len(acc) else 0
    points = triangles = 0
    colours = False
    for m in d.get("meshes") or []:
        for p in m.get("primitives") or []:
            if p.get("mode", 4) != 4:
                continue
            at = p.get("attributes") or {}
            n = count(at.get("POSITION"))
            points += n
            triangles += (count(p["indices"]) if "indices" in p else n) // 3
            colours = colours or "COLOR_0" in at
    side = None
    if d.get("images"):
        try:
            side = max((max(im.size) for im in _images(d, _bin(path, d))), default=None)
        except (OSError, ValueError):
            side = None
    return {"points": points, "triangles": triangles, "textures": side, "colours": colours}


def _bin(path: Path, d: dict) -> list[bytes | None]:
    """The bytes of each buffer: the file's own, or one written into the JSON. One kept in another file is not read."""
    out: list[bytes | None] = []
    own = None
    for b in d.get("buffers") or []:
        uri = b.get("uri")
        if uri is None:
            if own is None:
                with open(path, "rb") as f:
                    f.seek(12)
                    size, _ = struct.unpack("<II", f.read(8))
                    f.seek(size, 1)
                    head = f.read(8)
                    own = f.read(struct.unpack("<II", head)[0]) if len(head) == 8 and struct.unpack("<II", head)[1] == BIN_CHUNK else b""
            out.append(own)
        elif isinstance(uri, str) and uri.startswith("data:") and "," in uri:
            out.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            out.append(None)
    return out


def _view(d: dict, bins: list, i: int) -> tuple[bytes, int | None]:
    v = d["bufferViews"][i]
    data = bins[v["buffer"]]
    if data is None:
        raise OSError("The model's numbers are in another file.")
    start = v.get("byteOffset", 0)
    return data[start:start + v["byteLength"]], v.get("byteStride")


def _numbers(d: dict, bins: list, i: int):
    """An accessor's values as an array (count, parts), as numbers between 0 and 1 where the file says they are."""
    import numpy as np
    a = d["accessors"][i]
    kind, parts, n = np.dtype(_TYPES[a["componentType"]]), _SIZES[a["type"]], a["count"]
    if "bufferView" not in a:
        return np.zeros((n, parts), np.float32)
    data, stride = _view(d, bins, a["bufferView"])
    start, step = a.get("byteOffset", 0), kind.itemsize * parts
    if stride and stride != step:
        raw = np.frombuffer(data, np.uint8, offset=start)
        rows = np.lib.stride_tricks.as_strided(raw, (n, step), (stride, 1), writeable=False)
        got = np.ascontiguousarray(rows).view(kind).reshape(n, parts)
    else:
        got = np.frombuffer(data, kind, n * parts, start).reshape(n, parts)
    if a.get("normalized") and kind.kind in "ui":
        return got.astype(np.float32) / np.iinfo(kind).max
    return got


def _images(d: dict, bins: list) -> list:
    from PIL import Image
    out = []
    for im in d.get("images") or []:
        if "bufferView" in im:
            data = _view(d, bins, im["bufferView"])[0]
        elif isinstance(im.get("uri"), str) and im["uri"].startswith("data:") and "," in im["uri"]:
            data = base64.b64decode(im["uri"].split(",", 1)[1])
        else:
            raise OSError("The model's textures are in other files.")
        out.append(Image.open(io.BytesIO(data)))
    return out


def _placed(d: dict):
    """(mesh, where it stands) for each mesh of the scene shown: a 4x4 matrix, the nodes above it counted in."""
    import numpy as np
    nodes = d.get("nodes") or []

    def own(n: dict):
        if "matrix" in n:
            return np.array(n["matrix"], np.float64).reshape(4, 4).T
        m = np.eye(4)
        x, y, z, w = n.get("rotation", (0, 0, 0, 1))
        m[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        m[:3, :3] *= np.array(n.get("scale", (1, 1, 1)), np.float64)
        m[:3, 3] = n.get("translation", (0, 0, 0))
        return m

    scenes = d.get("scenes") or []
    roots = (scenes[d.get("scene", 0)].get("nodes") or []) if scenes else list(range(len(nodes)))
    out, todo, seen = [], [(i, np.eye(4)) for i in roots], set()
    while todo:
        i, above = todo.pop()
        if i in seen or not 0 <= i < len(nodes):
            continue
        seen.add(i)
        at = above @ own(nodes[i])
        if "mesh" in nodes[i]:
            out.append((nodes[i]["mesh"], at))
        todo += [(k, at) for k in nodes[i].get("children") or []]
    return out


def _surface(path: Path, samples: int):
    """Points spread evenly over the model's surface, each with the way its triangle faces and its colour:
    (where: n x 3, facing: n x 3, colour: n x 3 from 0 to 1). The same points every time."""
    import numpy as np
    d = described(path)
    if any(x in UNREAD for x in d.get("extensionsRequired") or []):
        raise OSError(f"{path.name} is packed in a way ComfyShelf cannot draw a picture of.")
    bins = _bin(path, d)
    textures: dict[int, object] = {}

    def texture(i: int):
        if i not in textures:
            src = (d.get("textures") or [])[i].get("source")
            from PIL import Image
            im = Image.open(io.BytesIO(_view(d, bins, d["images"][src]["bufferView"])[0])).convert("RGB")
            im.thumbnail((2048, 2048))
            textures[i] = np.asarray(im, np.float32) / 255
        return textures[i]

    parts = []  # (corners: t x 3 x 3, colours of the corners or None, uv of the corners or None, texture or None, tint)
    for mesh, at in _placed(d):
        for p in (d.get("meshes") or [])[mesh].get("primitives") or []:
            attrs = p.get("attributes") or {}
            if p.get("mode", 4) != 4 or "POSITION" not in attrs:
                continue
            where = _numbers(d, bins, attrs["POSITION"]).astype(np.float64)
            where = where @ at[:3, :3].T + at[:3, 3]
            tri = _numbers(d, bins, p["indices"]).reshape(-1).astype(np.int64) if "indices" in p else np.arange(len(where))
            tri = tri[:len(tri) // 3 * 3].reshape(-1, 3)
            tri = tri[(tri < len(where)).all(axis=1)]
            if not len(tri):
                continue
            mat = (d.get("materials") or [{}])[p["material"]] if "material" in p else {}
            pbr = mat.get("pbrMetallicRoughness") or {}
            tint = np.array((pbr.get("baseColorFactor") or (0.6, 0.6, 0.6, 1))[:3], np.float32)
            colours = _numbers(d, bins, attrs["COLOR_0"])[:, :3].astype(np.float32)[tri] if "COLOR_0" in attrs else None
            uv, tex = None, None
            if "baseColorTexture" in pbr and "TEXCOORD_0" in attrs:
                try:
                    tex = texture(pbr["baseColorTexture"]["index"])
                    uv = _numbers(d, bins, attrs["TEXCOORD_0"]).astype(np.float32)[tri]
                except (OSError, KeyError, IndexError, TypeError, ValueError):
                    uv = tex = None
            if "baseColorFactor" not in pbr and (colours is not None or tex is not None):
                tint = np.ones(3, np.float32)
            parts.append((where[tri], colours, uv, tex, tint))
    if not parts:
        raise OSError(f"{path.name} has no surface to show.")
    areas = [0.5 * np.linalg.norm(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]), axis=1) for c, *_ in parts]
    total = float(sum(a.sum() for a in areas))
    if not math.isfinite(total) or total <= 0:
        raise OSError(f"{path.name} has no surface to show.")
    rng = np.random.default_rng(7)
    got_where, got_facing, got_colour = [], [], []
    for (corners, colours, uv, tex, tint), area in zip(parts, areas):
        n = max(1, int(samples * float(area.sum()) / total))
        which = rng.choice(len(corners), n, p=area / area.sum()) if area.sum() > 0 else rng.integers(0, len(corners), n)
        u, v = rng.random(n, np.float32), rng.random(n, np.float32)
        over = u + v > 1
        u[over], v[over] = 1 - u[over], 1 - v[over]
        w = np.stack([1 - u - v, u, v], axis=1)  # how much of each corner the point is
        c = corners[which]
        got_where.append(np.einsum("nk,nkd->nd", w, c).astype(np.float32))
        facing = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
        got_facing.append((facing / np.maximum(np.linalg.norm(facing, axis=1, keepdims=True), 1e-20)).astype(np.float32))
        colour = np.broadcast_to(tint, (n, 3)).copy()
        if colours is not None:
            colour *= np.einsum("nk,nkd->nd", w, colours[which])
        if tex is not None:
            at_uv = np.einsum("nk,nkd->nd", w, uv[which])
            x = np.floor((at_uv[:, 0] % 1.0) * tex.shape[1]).astype(np.int64).clip(0, tex.shape[1] - 1)
            y = np.floor((at_uv[:, 1] % 1.0) * tex.shape[0]).astype(np.int64).clip(0, tex.shape[0] - 1)
            colour *= tex[y, x] ** 2.2  # (a texture's colours are stored for the eye: brought to light before shading)
            colour **= 1 / 2.2
        got_colour.append(colour)
    return np.concatenate(got_where), np.concatenate(got_facing), np.concatenate(got_colour).clip(0, 1)


def drawn(path: Path, turn: float = 35.0, tilt: float = 18.0, side: int = SIDE, samples: int = SAMPLES):
    """A picture of the model (PIL, side x side), seen from a little above and to the right: turn and tilt in degrees.
    Its surface is drawn as a great many points, the nearest one to the eye kept at each pixel, lit from the eye's side."""
    import numpy as np
    from PIL import Image
    where, facing, colour = _surface(path, samples)
    low, high = where.min(axis=0), where.max(axis=0)
    where = (where - (low + high) / 2) / max(float(np.linalg.norm(high - low)) / 2, 1e-12)  # inside a ball of radius 1
    a, b = math.radians(turn), math.radians(tilt)
    spin = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]], np.float32)
    lean = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]], np.float32)
    seen = lean @ spin
    where, facing = where @ seen.T, facing @ seen.T
    far = 3.2 - where[:, 2]  # the eye is 3.2 away, looking down -z: a little of the depth is seen
    scale = side * 0.46 * 3.2
    px = np.floor(side / 2 + where[:, 0] / far * scale).astype(np.int64)
    py = np.floor(side / 2 - where[:, 1] / far * scale).astype(np.int64)
    light = np.array([0.35, 0.5, 0.79], np.float32)
    lit = 0.32 + 0.68 * np.abs(facing @ light)  # (a triangle seen from behind is lit the same: a model with a hole is still seen)
    shade = (colour * lit[:, None]).clip(0, 1)
    # each point covers its pixel and the three beside it: with one pixel each, what is behind shows between the points
    flat = np.concatenate([(py + dy) * side + px + dx for dy in (0, 1) for dx in (0, 1)])
    ok = np.concatenate([(px + dx >= 0) & (px + dx < side) & (py + dy >= 0) & (py + dy < side) for dy in (0, 1) for dx in (0, 1)])
    flat, far, shade = flat[ok], np.tile(far, 4)[ok], np.tile(shade, (4, 1))[ok]
    order = np.lexsort((far, flat))  # by pixel, the nearest to the eye first
    flat = flat[order]
    first = np.ones(len(flat), bool)
    first[1:] = flat[1:] != flat[:-1]  # the nearest point of each pixel: the one that is seen
    img = np.empty((side * side, 3), np.float32)
    img[:] = np.array(BACK, np.float32) / 255
    hit = np.zeros(side * side, bool)
    img[flat[first]] = shade[order][first]
    hit[flat[first]] = True
    deep = np.full(side * side, np.inf, np.float32)
    deep[flat[first]] = far[order][first]
    img, hit, deep = img.reshape(side, side, 3), hit.reshape(side, side), deep.reshape(side, side)
    # a pixel that shows something well behind what is right beside it is a gap between points: it takes that neighbour's colour
    near, near_colour = deep.copy(), img.copy()
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        d2 = np.roll(deep, (dy, dx), (0, 1))
        closer = d2 < near
        near[closer] = d2[closer]
        near_colour[closer] = np.roll(img, (dy, dx), (0, 1))[closer]
    gap = hit & (deep > near + 0.05)
    img[gap] = near_colour[gap]
    for _ in range(2):  # the pixels no point fell on, inside the model: their neighbours' colour
        acc, n = np.zeros_like(img), np.zeros((side, side), np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            moved_hit = np.roll(hit, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * moved_hit[..., None]
            n += moved_hit
        fill = ~hit & (n >= 2)
        img[fill] = acc[fill] / n[fill][:, None]
        hit = hit | fill
    return Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB")
