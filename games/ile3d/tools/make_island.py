#!/usr/bin/env python3
"""The island of games/ile3d: its heights and the scene.

    python3 games/ile3d/tools/make_island.py      # needs numpy (WSL)

Writes grids/heights.json and scenes/beach.json. World units are metres, x to the right, z towards the
south; the bay opens to the east (+x). The sea is at height 0.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

GAME = Path(__file__).resolve().parent.parent
SIZE = 480.0  # metres a side
STEP = 3.0  # metres between two numbers of the grids
CELL = 2.0  # metres a side of the cells of the relief


# ---------------------------------------------------------------- noise and shapes
def noise(x, z, seed):
    def number(i, j):
        h = (i.astype(np.uint32) * np.uint32(374761393)) ^ (j.astype(np.uint32) * np.uint32(668265263))
        h ^= np.uint32(seed * 1274126177 & 0xFFFFFFFF)
        h = (h ^ (h >> 13)) * np.uint32(1274126177)
        return (h ^ (h >> 16)).astype(np.float64) / 0xFFFFFFFF

    i, j = np.floor(x).astype(np.int64), np.floor(z).astype(np.int64)
    u, v = x - i, z - j
    u, v = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
    top = number(i, j) * (1 - u) + number(i + 1, j) * u
    low = number(i, j + 1) * (1 - u) + number(i + 1, j + 1) * u
    return top * (1 - v) + low * v


def fbm(x, z, scale, seed, octaves=4):
    """From -1 to 1, bumps about `scale` wide."""
    total, whole, strength, f = 0.0, 0.0, 1.0, 1.0 / scale
    for k in range(octaves):
        total = total + strength * noise(x * f + 1000, z * f + 1000, seed + k)
        whole += strength
        strength *= 0.5
        f *= 2.03
    return 2 * total / whole - 1


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mound(x, z, cx, cz, sx, sz=None):
    sz = sz or sx
    return np.exp(-(((x - cx) / sx) ** 2 + ((z - cz) / sz) ** 2) / 2)


def smooth_max(a, b, k):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b * (1 - h) + a * h + k * h * (1 - h)


# ---------------------------------------------------------------- the island
def inland(x, z):
    """How far inside the coast (metres, below 0 in the sea), about."""
    wx = x + 9 * fbm(x, z, 70, 11) + 3 * fbm(x, z, 22, 12)
    wz = z + 9 * fbm(x, z, 70, 21) + 3 * fbm(x, z, 22, 22)
    disc = lambda cx, cz, r: r - np.hypot(wx - cx, wz - cz)
    land = smooth_max(disc(-45, 5, 112), disc(20, -92, 62), 30)
    land = smooth_max(land, disc(12, 98, 58), 34)
    bay = disc(118, 4, 92)
    return -smooth_max(-land, bay, 14)


def heights(x, z):
    d = inland(x, z)
    # How wide the beach is: broad in the bay, narrow around the rest of the coast.
    bay = mound(x, z, 30, 5, 34, 62)
    beach = 7 + 17 * bay
    shore = np.where(d < 0, np.maximum(d * 0.17, -3.4), 0)
    dry = 0.075 * np.clip(d, 0, beach) + 0.5 * ss(beach * 0.55, beach, d)
    # Behind it: rising ground, a big hill to the west of the bay, a headland that closes it to
    # the north, low hills and a meadow to the south.
    rise = ss(beach, beach + 58, d)
    hills = (4.5 * ss(beach, beach + 26, d)
             + rise * (50 * mound(x, z, -44, -30, 34, 44) + 26 * mound(x, z, -84, 34, 34)
                       + 24 * mound(x, z, -20, -96, 30, 24))
             + ss(beach * 0.6, beach + 24, d) * 19 * mound(x, z, 30, -104, 24, 17)
             + rise * 9 * mound(x, z, 6, 104, 30))
    rough = ss(beach + 4, beach + 34, d) * ss(3, 14, hills)
    h = shore + dry + hills + rough * (4.2 * fbm(x, z, 38, 31) + 1.2 * fbm(x, z, 12, 41))
    h += 0.10 * fbm(x, z, 9, 51, 2) * ss(-6, 4, d)
    # The lagoon: a sandy floor with coral heads, a reef that breaks here and there, then the deep.
    sea = ss(-6, -24, d)
    h += sea * (0.7 * fbm(x, z, 26, 61) + 1.3 * ss(0.35, 0.8, fbm(x, z, 11, 62)))
    reef = np.exp(-(((d + 74) / 8) ** 2)) * ss(-0.35, 0.15, fbm(x, z, 60, 71))
    h += reef * 3.0
    h -= 15 * ss(-84, -125, d)
    return h


def grid(values, name, digits):
    rows = [[round(float(v), digits) for v in row] for row in values]
    text = ",\n    ".join("[" + ", ".join(f"{v:g}" for v in row) + "]" for row in rows)
    path = GAME / "grids" / f"{name}.json"
    path.write_text(f'{{\n  "schema_version": 1,\n  "name": "{name}",\n  "rows": [\n    {text}\n  ]\n}}\n',
                    encoding="utf-8", newline="\n")
    print(f"{path.relative_to(GAME)}: {values.shape[1]} x {values.shape[0]}, "
          f"{values.min():.1f} to {values.max():.1f}")


def make():
    along = np.arange(-SIZE / 2, SIZE / 2 + STEP / 2, STEP)
    x, z = np.meshgrid(along, along)
    h = heights(x, z)
    d = inland(x, z)
    grid(h, "heights", 2)
    return d


# ---------------------------------------------------------------- the scene
def coast(z, inside=0.0, x0=20.0, x1=140.0):
    """The x of the bay's shore at `z`, `inside` metres inland of the water's edge."""
    xs = np.linspace(x0, x1, 2400)
    d = inland(xs, np.full_like(xs, z))
    over = np.nonzero(d < inside)[0]
    return float(xs[over[0]]) if len(over) else x1


def layer(order, first, second=None, **more):
    """A terrain3d.Layer: colours as 0xRRGGBB."""
    fields = {"order": order}
    for name, colour in (("", first), ("2", second)):
        if colour is not None:
            fields |= {f"red{name}": colour >> 16, f"green{name}": colour >> 8 & 255, f"blue{name}": colour & 255}
    return {"components": {"terrain3d.Layer": fields | more}}


LAYERS = [
    # The floor of the lagoon, then the deep.
    layer(0, 0xD9C79C, 0xC4B184, share=0.5, patch=9, vary=0.05),
    layer(1, 0x6F7F6A, 0x4F6F66, to=-0.9, slope_from=17, share=0.5, patch=5),
    layer(2, 0x9A9A80, to=-7, ragged=1.5),
    # The beach: wet at the edge of the water, dry above it.
    layer(3, 0xB9A57E, 0xAE9A74, **{"from": -0.25}, to=0.4, ragged=0.08, patch=6, share=0.5,
          vary=0.03, roughness=0.45),
    layer(4, 0xDCC9A0, 0xCFBB92, **{"from": 0.4}, ragged=0.08, patch=7, share=0.45, vary=0.045),
    # The dune grass, the grass, and the rock wherever it is steep.
    layer(5, 0xB9B56E, 0xA3AB62, **{"from": 2.5}, ragged=0.5, patch=6, share=0.5, vary=0.08),
    layer(6, 0x5C8A3E, 0x4C7C38, **{"from": 3.5}, ragged=0.8, patch=12, share=0.45, vary=0.09),
    layer(7, 0x3F6E31, 0x4A7A36, **{"from": 12}, ragged=4, patch=14, share=0.4, vary=0.1),
    layer(8, 0x7D7468, 0x6D665B, **{"from": -0.5}, slope_from=41, ragged=0.5, patch=6, share=0.5,
          vary=0.08, roughness=0.85),
]


def scene():
    start_z = 34.0
    start_x = coast(start_z, 13)
    entities = [
        {"name": "world", "components": {
            # Dawn: the sun comes up low over the sea, to the east.
            "light3d.Sky": {"top_red": 74, "top_green": 118, "top_blue": 186,
                            "horizon_red": 244, "horizon_green": 190, "horizon_blue": 172},
            "light3d.Sun": {"yaw": 108, "elevation": 14, "red": 255, "green": 196, "blue": 150,
                            "intensity": 1.0, "ambient_red": 150, "ambient_green": 152, "ambient_blue": 186,
                            "ground_red": 110, "ground_green": 92, "ground_blue": 84},
            "light3d.Fog": {"red": 226, "green": 190, "blue": 186, "start": 90, "end": 700, "sky": True}}},
        {"name": "island", "components": {
            "transform3d.Position": {},
            "terrain3d.Terrain": {"width": SIZE, "depth": SIZE, "cell": CELL, "grid": "heights",
                                  "detail": 0.18, "detail_scale": 5, "noise_from": 1, "noise_full": 5},
            "collision3d.Solid": {"friction": 6}}},
        *LAYERS,
        # A stand-in for the sea.
        {"name": "sea", "components": {
            "transform3d.Position": {"y": -0.5},
            "mesh3d.Box": {"width": 6000, "height": 1, "depth": 6000},
            "mesh3d.Material": {"red": 58, "green": 142, "blue": 150}}},
        {"name": "walker", "components": {
            "transform3d.Position": {"x": round(start_x, 2), "y": 3, "z": start_z},
            "transform3d.Velocity": {},
            "tag.Tag": {"tag": "walker"},
            "collision3d.Capsule": {"radius": 0.35, "height": 1.8},
            "collision3d.Contacts": {},
            "rigid3d.Body": {},
            "rigid3d.Push": {"force": 45, "max_speed": 4, "frame": "eye"},
            "camera3d.Target": {}}},
        {"name": "camera", "components": {
            "transform3d.Position": {},
            "tag.Tag": {"tag": "eye"},
            "camera3d.Camera": {"fov": 62, "far_clip": 3000, "look_y": 0.7},
            "camera3d.Orbit": {"distance": 6, "yaw": 0, "pitch": 6, "yaw_action": "turn", "pitch_action": "tilt",
                               "zoom_action": "zoom", "min_pitch": -10, "min_distance": 2, "max_distance": 400}}},
    ]
    write_scene("beach", entities)


def write_scene(name, entities):
    lines = ",\n    ".join(json.dumps(entity) for entity in entities)
    (GAME / "scenes" / f"{name}.json").write_text(
        "// Written by tools/make_island.py: change it there.\n"
        f'{{\n  "schema_version": 1,\n  "name": "{name}",\n  "entities": [\n    {lines}\n  ]\n}}\n',
        encoding="utf-8", newline="\n")


if __name__ == "__main__":
    (GAME / "grids").mkdir(exist_ok=True)
    make()
    scene()
