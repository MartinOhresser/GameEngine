"""Writes a Model as a binary glTF 2.0 file (.glb), and reads one back (tests, inspection).

What is written (the contract shared with the engine's loader, ADR 0020):
- Y up, metres, triangles (mode 4) with indices (unsigned short, or unsigned int past 65535);
- POSITION (with min and max) and NORMAL, float; COLOR_0 (float RGB, multiplies the base colour)
  and TEXCOORD_0 only when a piece asks for them;
- one glTF mesh per node, one primitive per material;
- pbrMetallicRoughness factors, emissiveFactor, KHR_materials_emissive_strength above 1,
  alphaMode OPAQUE or MASK, doubleSided, KHR_materials_diffuse_transmission;
- nodes with translation, rotation and scale; sockets are nodes named socket_<name>, without mesh.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

from . import transform as T
from .geometry import Mesh
from .model import Material, Model, Node

GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
ARRAY_BUFFER = 34962
ELEMENT_ARRAY_BUFFER = 34963
FLOAT = 5126
UNSIGNED_SHORT = 5123
UNSIGNED_INT = 5125
PRECISION = 1e-4          # positions are rounded to a tenth of a millimetre: identical files everywhere


def _emit(mesh: Mesh, want_uv: bool):
    """Vertices, normals, colours, uvs and triangle indices of one mesh, flat or smooth."""
    tris, owner = mesh.triangles()
    fn = mesh.face_normals()
    fc = mesh.face_colors()
    if mesh.smooth:
        n = np.zeros_like(mesh.vertices)
        c = np.zeros_like(mesh.vertices)
        cnt = np.zeros((len(mesh.vertices), 1))
        a, b, d = (mesh.vertices[tris[:, i]] for i in range(3))
        area = np.linalg.norm(np.cross(b - a, d - a), axis=1)[:, None]
        for i in range(3):
            np.add.at(n, tris[:, i], fn[owner] * area)
            np.add.at(c, tris[:, i], fc[owner])
            np.add.at(cnt, tris[:, i], 1.0)
        length = np.linalg.norm(n, axis=1, keepdims=True)
        used = cnt[:, 0] > 0
        pos = mesh.vertices[used]
        nrm = (n / np.where(length > 0, length, 1.0))[used]
        col = (c / np.maximum(cnt, 1))[used]
        remap = np.cumsum(used) - 1
        idx = remap[tris]
        face_n = nrm
    else:
        keys = owner[:, None] * len(mesh.vertices) + tris
        uniq, inverse = np.unique(keys.ravel(), return_inverse=True)
        vert = uniq % len(mesh.vertices)
        face = uniq // len(mesh.vertices)
        pos = mesh.vertices[vert]
        nrm = fn[face]
        col = fc[face]
        idx = inverse.reshape(-1, 3)
        face_n = nrm
    uv = None
    if want_uv:
        uv = np.zeros((len(pos), 2))
        if mesh.uv_scale > 0:
            axis = np.argmax(np.abs(face_n), axis=1)
            plane = np.array([(2, 1), (0, 2), (0, 1)])[axis]
            uv = np.stack((pos[np.arange(len(pos)), plane[:, 0]], -pos[np.arange(len(pos)), plane[:, 1]]), axis=1)
            uv *= mesh.uv_scale
    return pos, nrm, col, uv, idx


class _Writer:
    def __init__(self) -> None:
        self.bin = bytearray()
        self.views: list[dict] = []
        self.accessors: list[dict] = []

    def add(self, array: np.ndarray, kind: str, component: int, target: int | None, bounds: bool = False) -> int:
        while len(self.bin) % 4:
            self.bin.append(0)
        data = array.tobytes()
        view = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target is not None:
            view["target"] = target
        self.views.append(view)
        self.bin += data
        acc = {"bufferView": len(self.views) - 1, "componentType": component, "count": int(array.shape[0]),
               "type": kind}
        if bounds:
            acc["min"] = [float(v) for v in np.atleast_1d(array.min(axis=0))]
            acc["max"] = [float(v) for v in np.atleast_1d(array.max(axis=0))]
        self.accessors.append(acc)
        return len(self.accessors) - 1


def _material_json(m: Material) -> dict:
    out = {"name": m.name, "pbrMetallicRoughness": {
        "baseColorFactor": [round(v, 6) for v in m.base()],
        "metallicFactor": round(float(m.metallic), 4),
        "roughnessFactor": round(float(m.roughness), 4)}}
    glow = m.glow()
    if glow is not None:
        out["emissiveFactor"] = [round(v, 6) for v in glow]
        if m.emissive_strength > 1.0:
            out["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": float(m.emissive_strength)}}
    if m.through > 0.0:
        out.setdefault("extensions", {})["KHR_materials_diffuse_transmission"] = {
            "diffuseTransmissionFactor": round(float(m.through), 4)}
    if m.alpha_cutoff is not None:
        out["alphaMode"] = "MASK"
        out["alphaCutoff"] = float(m.alpha_cutoff)
    if m.double_sided:
        out["doubleSided"] = True
    if m.tint:
        out["extras"] = {"tint": True}
    return out


def to_glb(model: Model) -> bytes:
    w = _Writer()
    materials: list[Material] = []
    meshes: list[dict] = []
    nodes: list[dict] = []

    def material_index(m: Material) -> int:
        for i, known in enumerate(materials):
            if known == m:
                return i
        if any(k.name == m.name for k in materials):
            raise ValueError(f"two different materials named {m.name!r} in {model.name}")
        materials.append(m)
        return len(materials) - 1

    def node_json(node: Node) -> int:
        entry: dict = {"name": node.name}
        nodes.append(entry)
        index = len(nodes) - 1
        t, r, s = T.decompose(node.matrix)
        if any(abs(v) > 1e-9 for v in t):
            entry["translation"] = [round(v, 6) for v in t]
        if abs(r[3] - 1.0) > 1e-9:
            entry["rotation"] = [round(v, 7) for v in r]
        if any(abs(v - 1.0) > 1e-9 for v in s):
            entry["scale"] = [round(v, 6) for v in s]
        if node.parts:
            entry["mesh"] = mesh_json(node)
        kids = [node_json(c) for c in node.children]
        if kids:
            entry["children"] = kids
        return index

    def mesh_json(node: Node) -> int:
        groups: dict[int, list[Mesh]] = {}
        for mesh, mat in node.parts:
            groups.setdefault(material_index(mat), []).append(mesh)
        prims = []
        for mi in sorted(groups):
            parts = groups[mi]
            want_uv = any(m.uv_scale > 0 for m in parts)
            want_color = any(m.colors is not None for m in parts)
            pos, nrm, col, uvs, idx, base = [], [], [], [], [], 0
            for m in parts:
                p, n, c, uv, i = _emit(m, want_uv)
                pos.append(p)
                nrm.append(n)
                col.append(c)
                uvs.append(uv)
                idx.append(i + base)
                base += len(p)
            p = (np.round(np.concatenate(pos) / PRECISION) * PRECISION).astype(np.float32)
            n = np.concatenate(nrm).astype(np.float32)
            attrs = {"POSITION": w.add(p, "VEC3", FLOAT, ARRAY_BUFFER, bounds=True),
                     "NORMAL": w.add(n, "VEC3", FLOAT, ARRAY_BUFFER)}
            if want_color:
                c = np.clip(np.concatenate(col), 0.0, 1.0).astype(np.float32)
                attrs["COLOR_0"] = w.add(c, "VEC3", FLOAT, ARRAY_BUFFER)
            if want_uv:
                attrs["TEXCOORD_0"] = w.add(np.concatenate(uvs).astype(np.float32), "VEC2", FLOAT, ARRAY_BUFFER)
            i = np.concatenate(idx).ravel()
            small = len(p) <= 65535
            i = i.astype(np.uint16 if small else np.uint32)
            ind = w.add(i, "SCALAR", UNSIGNED_SHORT if small else UNSIGNED_INT, ELEMENT_ARRAY_BUFFER)
            prims.append({"attributes": attrs, "indices": ind, "material": mi, "mode": 4})
        meshes.append({"name": node.name, "primitives": prims})
        return len(meshes) - 1

    root = node_json(model.root)

    def animation_json(clip) -> dict:
        indices = {n["name"]: i for i, n in enumerate(nodes)}
        samplers, channels, inputs = [], [], {}
        for name, path, times, values in clip.tracks:
            if name not in indices:
                raise ValueError(f"animation {clip.name!r} moves an unknown node {name!r}")
            key = tuple(times)
            if key not in inputs:
                inputs[key] = w.add(np.array(times, dtype=np.float32), "SCALAR", FLOAT, None, bounds=True)
            out = w.add(np.round(np.array(values, dtype=float), 6).astype(np.float32),
                        "VEC4" if path == "rotation" else "VEC3", FLOAT, None)
            channels.append({"sampler": len(samplers), "target": {"node": indices[name], "path": path}})
            samplers.append({"input": inputs[key], "output": out, "interpolation": "LINEAR"})
        return {"name": clip.name, "samplers": samplers, "channels": channels,
                "extras": {"loop": clip.loop, **clip.extras}}

    animations = [animation_json(c) for c in model.clips]
    gltf: dict = {"asset": {"version": "2.0", "generator": "ge modelkit (tools/modelkit)"},
                  "scene": 0, "scenes": [{"name": model.name, "nodes": [root]}], "nodes": nodes}
    if animations:
        gltf["animations"] = animations
    if meshes:
        gltf["meshes"] = meshes
        gltf["materials"] = [_material_json(m) for m in materials]
        gltf["accessors"] = w.accessors
        gltf["bufferViews"] = w.views
        gltf["buffers"] = [{"byteLength": len(w.bin)}]
    used = []
    if any(m.emissive is not None and m.emissive_strength > 1.0 for m in materials):
        used.append("KHR_materials_emissive_strength")
    if any(m.through > 0.0 for m in materials):
        used.append("KHR_materials_diffuse_transmission")
    if used:
        gltf["extensionsUsed"] = used
    text = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    text += b" " * (-len(text) % 4)
    body = bytes(w.bin) + b"\0" * (-len(w.bin) % 4)
    chunks = struct.pack("<II", len(text), CHUNK_JSON) + text
    if body:
        chunks += struct.pack("<II", len(body), CHUNK_BIN) + body
    return struct.pack("<III", GLB_MAGIC, 2, 12 + len(chunks)) + chunks


def write_glb(model: Model, path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(to_glb(model))


# ---------------------------------------------------------------------- reading back
class Glb:
    """A parsed .glb: its JSON and its binary chunk, with typed access to accessors."""

    COMPONENTS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

    def __init__(self, data: bytes):
        magic, version, length = struct.unpack_from("<III", data, 0)
        if magic != GLB_MAGIC or version != 2 or length != len(data):
            raise ValueError("not a glTF 2.0 binary file, or a wrong length")
        offset, self.json, self.bin = 12, None, b""
        while offset < length:
            size, kind = struct.unpack_from("<II", data, offset)
            if size % 4:
                raise ValueError("chunk not aligned on 4 bytes")
            chunk = data[offset + 8: offset + 8 + size]
            if kind == CHUNK_JSON:
                self.json = json.loads(chunk.decode("utf-8"))
            elif kind == CHUNK_BIN:
                self.bin = chunk
            offset += 8 + size
        if self.json is None:
            raise ValueError("no JSON chunk")

    @classmethod
    def load(cls, path) -> Glb:
        return cls(Path(path).read_bytes())

    def accessor(self, index: int) -> np.ndarray:
        acc = self.json["accessors"][index]
        view = self.json["bufferViews"][acc["bufferView"]]
        dtype = self.COMPONENTS[acc["componentType"]]
        width = self.WIDTH[acc["type"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        if start % np.dtype(dtype).itemsize:
            raise ValueError(f"accessor {index} is not aligned")
        count = acc["count"] * width
        arr = np.frombuffer(self.bin, dtype=dtype, count=count, offset=start)
        return arr.reshape(-1, width) if width > 1 else arr

    def primitives(self):
        """(node name, world matrix, primitive) for every primitive of the default scene."""
        def walk(i, parent):
            node = self.json["nodes"][i]
            m = np.eye(4)
            if "matrix" in node:
                m = np.array(node["matrix"]).reshape(4, 4).T
            else:
                t = node.get("translation", (0, 0, 0))
                x, y, z, w_ = node.get("rotation", (0, 0, 0, 1))
                s = node.get("scale", (1, 1, 1))
                r = np.array(((1 - 2 * (y * y + z * z), 2 * (x * y - z * w_), 2 * (x * z + y * w_)),
                              (2 * (x * y + z * w_), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w_)),
                              (2 * (x * z - y * w_), 2 * (y * z + x * w_), 1 - 2 * (x * x + y * y))))
                m[:3, :3] = r * np.array(s)
                m[:3, 3] = t
            world = parent @ m
            if "mesh" in node:
                for prim in self.json["meshes"][node["mesh"]]["primitives"]:
                    yield node.get("name", ""), world, prim
            for c in node.get("children", []):
                yield from walk(c, world)

        for root in self.json["scenes"][self.json.get("scene", 0)]["nodes"]:
            yield from walk(root, np.eye(4))

    def animations(self) -> list[dict]:
        """Each animation: its name, loop, duration and extras."""
        out = []
        for a in self.json.get("animations", []):
            extras = dict(a.get("extras", {}))
            duration = max((self.json["accessors"][s["input"]]["max"][0] for s in a["samplers"]), default=0.0)
            out.append({"name": a.get("name", ""), "duration": round(float(duration), 4), "loop": extras.pop("loop", True),
                        **extras})
        return out

    def nodes_named(self, prefix: str) -> list[str]:
        return [n.get("name", "") for n in self.json["nodes"] if n.get("name", "").startswith(prefix)]

    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        pts = []
        for _, world, prim in self.primitives():
            pts.append(T.apply(world, self.accessor(prim["attributes"]["POSITION"]).astype(float)))
        p = np.concatenate(pts)
        return p.min(axis=0), p.max(axis=0)

    def triangle_count(self) -> int:
        return sum(self.json["accessors"][prim["indices"]]["count"] // 3 for _, _, prim in self.primitives())
