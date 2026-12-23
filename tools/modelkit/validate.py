"""Checks a .glb against the contract of ADR 0020 (what the engine's loader accepts)."""

from __future__ import annotations

import numpy as np

from .gltf import ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER, FLOAT, UNSIGNED_INT, UNSIGNED_SHORT, Glb

ALLOWED_EXTENSIONS = {"KHR_materials_emissive_strength", "KHR_materials_diffuse_transmission"}
ALLOWED_ATTRIBUTES = {"POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"}


def check(glb: Glb, ground: float | None = 0.02) -> list[str]:
    """The ways glb breaks the contract (an empty list when it is fine). ground: how far below
    y = 0 the model may go (None: no check of the origin)."""
    j = glb.json
    errors: list[str] = []
    if j.get("asset", {}).get("version") != "2.0":
        errors.append("asset.version is not 2.0")
    for key in ("skins", "cameras"):
        if j.get(key):
            errors.append(f"{key} are not part of the contract yet")
    used = set(j.get("extensionsUsed", []))
    if used - ALLOWED_EXTENSIONS:
        errors.append(f"extensions not allowed: {sorted(used - ALLOWED_EXTENSIONS)}")
    if j.get("extensionsRequired"):
        errors.append("extensionsRequired must stay empty")
    for k, view in enumerate(j.get("bufferViews", [])):
        if view.get("byteOffset", 0) % 4:
            errors.append(f"bufferView {k} is not aligned on 4 bytes")
        if view.get("byteOffset", 0) + view["byteLength"] > len(glb.bin):
            errors.append(f"bufferView {k} runs past the buffer")
    for k, mat in enumerate(j.get("materials", [])):
        if mat.get("alphaMode", "OPAQUE") not in ("OPAQUE", "MASK"):
            errors.append(f"material {k}: alphaMode {mat['alphaMode']} (OPAQUE or MASK only)")
        if "pbrMetallicRoughness" not in mat:
            errors.append(f"material {k} has no pbrMetallicRoughness")
    errors += _check_animations(glb)
    count = 0
    for name, _, prim in glb.primitives():
        count += 1
        errors += _check_primitive(glb, name, prim)
    if count == 0:
        errors.append("no mesh")
    for name in glb.nodes_named("socket_"):
        node = next(n for n in j["nodes"] if n.get("name") == name)
        if "mesh" in node:
            errors.append(f"{name} has a mesh (a socket is an empty node)")
    if ground is not None and count and not errors:
        lo, hi = glb.bounds()
        if lo[1] < -ground:
            errors.append(f"goes {-lo[1]:.3f} m below its origin (the base must be at y = 0)")
        if lo[1] > 0.02:
            errors.append(f"floats {lo[1]:.3f} m above its origin (the base must be at y = 0)")
        if not (lo[0] <= 1e-6 <= hi[0] + 2e-6 and lo[2] <= 1e-6 <= hi[2] + 2e-6):
            errors.append("the origin is outside the model's footprint")
    return errors


def _check_animations(glb: Glb) -> list[str]:
    j = glb.json
    errors = []
    for a in j.get("animations", []):
        where = f"animation {a.get('name', '?')!r}"
        if not a.get("name") or not a.get("channels"):
            errors.append(f"{where}: needs a name and channels")
            continue
        for channel in a["channels"]:
            target = channel["target"]
            sampler = a["samplers"][channel["sampler"]]
            if target.get("node", -1) not in range(len(j["nodes"])) or target.get("path") not in ("rotation", "translation"):
                errors.append(f"{where}: a channel must move or turn a node")
                continue
            if sampler.get("interpolation", "LINEAR") not in ("LINEAR", "STEP"):
                errors.append(f"{where}: {sampler['interpolation']} (LINEAR or STEP only)")
            times, values = glb.accessor(sampler["input"]), glb.accessor(sampler["output"])
            if len(times) != len(values) or len(times) < 2 or times[0] != 0 or np.any(np.diff(times) <= 0):
                errors.append(f"{where}: keys must start at 0, increase, and have one value each")
            elif target["path"] == "rotation" and not np.allclose(np.linalg.norm(values, axis=1), 1.0, atol=1e-3):
                errors.append(f"{where}: rotations must be unit quaternions")
    return errors


def _check_primitive(glb: Glb, name: str, prim: dict) -> list[str]:
    j = glb.json
    errors = []
    where = f"mesh {name!r}"
    if prim.get("mode", 4) != 4:
        errors.append(f"{where}: not triangles")
    attrs = prim.get("attributes", {})
    for key in ("POSITION", "NORMAL"):
        if key not in attrs:
            errors.append(f"{where}: no {key}")
    if set(attrs) - ALLOWED_ATTRIBUTES:
        errors.append(f"{where}: attributes not in the contract: {sorted(set(attrs) - ALLOWED_ATTRIBUTES)}")
    if "indices" not in prim:
        errors.append(f"{where}: not indexed")
    if errors:
        return errors
    pos_acc = j["accessors"][attrs["POSITION"]]
    n = pos_acc["count"]
    for key, index in attrs.items():
        acc = j["accessors"][index]
        if acc["count"] != n:
            errors.append(f"{where}: {key} has {acc['count']} values for {n} vertices")
        if acc["componentType"] != FLOAT:
            errors.append(f"{where}: {key} is not float")
        if j["bufferViews"][acc["bufferView"]].get("target", ARRAY_BUFFER) != ARRAY_BUFFER:
            errors.append(f"{where}: {key} is not in a vertex buffer")
    if "min" not in pos_acc or "max" not in pos_acc:
        errors.append(f"{where}: POSITION has no min and max")
    pos = glb.accessor(attrs["POSITION"])
    if not np.isfinite(pos).all():
        errors.append(f"{where}: POSITION is not finite")
    elif "min" in pos_acc and not (np.allclose(pos.min(axis=0), pos_acc["min"], atol=1e-6)
                                    and np.allclose(pos.max(axis=0), pos_acc["max"], atol=1e-6)):
        errors.append(f"{where}: POSITION min and max are wrong")
    nrm = glb.accessor(attrs["NORMAL"])
    if not np.allclose(np.linalg.norm(nrm, axis=1), 1.0, atol=1e-3):
        errors.append(f"{where}: NORMAL is not of unit length")
    if "COLOR_0" in attrs:
        col = glb.accessor(attrs["COLOR_0"])
        if col.min() < 0 or col.max() > 1:
            errors.append(f"{where}: COLOR_0 outside [0, 1]")
    idx_acc = j["accessors"][prim["indices"]]
    if idx_acc["componentType"] not in (UNSIGNED_SHORT, UNSIGNED_INT):
        errors.append(f"{where}: indices are not unsigned short or int")
    if j["bufferViews"][idx_acc["bufferView"]].get("target") != ELEMENT_ARRAY_BUFFER:
        errors.append(f"{where}: indices are not in an index buffer")
    idx = glb.accessor(prim["indices"])
    if len(idx) % 3:
        errors.append(f"{where}: index count is not a multiple of 3")
    elif len(idx) and idx.max() >= n:
        errors.append(f"{where}: an index points past the vertices")
    else:
        tri = idx.reshape(-1, 3).astype(np.int64)
        a, b, c = (pos[tri[:, i]].astype(float) for i in range(3))
        cross = np.cross(b - a, c - a)
        area = np.linalg.norm(cross, axis=1)
        if (area < 1e-12).sum() > max(2, len(tri) // 50):
            errors.append(f"{where}: {(area < 1e-12).sum()} degenerate triangles")
        # Flat faces: the stored normal must agree with the winding of the triangle.
        ok = area > 1e-7                    # slivers may flip when positions are rounded
        if ok.any():
            facing = np.einsum("ij,ij->i", cross[ok] / area[ok, None], nrm[tri[ok, 0]].astype(float))
            if (facing < -0.2).mean() > 0.02:
                errors.append(f"{where}: normals disagree with the triangle winding")
    return errors
