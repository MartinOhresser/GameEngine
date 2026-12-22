#!/usr/bin/env python3
"""The island of games/ile3d: its heights, where its forest and its palms grow, and the scene.

    python3 games/ile3d/tools/make_island.py      # needs numpy (WSL)
    python3 games/ile3d/tools/ambiance.py         # its sounds

Writes grids/*.json, scenes/beach.json and the "models" of game.json (run make_models.py first). World units are metres, x to the right, z towards the
south; the bay opens to the east (+x). The sea is at height 0.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

from ambiance import ambiance, burning, world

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
    # Hardly a ripple on the sand: under a low sun, the least slope of a facet shows.
    h += (0.03 + 0.09 * ss(beach, beach + 8, d)) * fbm(x, z, 9, 51, 2) * ss(-6, 4, d)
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
    # The forest covers the hills, with clearings; not the meadow of the south.
    forest = ss(4.0, 8.0, h) * ss(-0.75, -0.35, fbm(x, z, 40, 81)) * (1 - ss(62, 84, z))
    grid(np.clip(forest, 0, 1), "forest", 2)
    # Palms: a fringe behind the sand, in groves.
    fringe = ss(1.1, 1.7, h) * (1 - ss(7, 14, h)) * ss(-0.25, 0.45, fbm(x, z, 24, 91))
    grid(np.clip(fringe, 0, 1), "palms", 2)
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
    # The beach: dark where the waves wet it, damp above, then dry. Neighbours hardly differ.
    layer(3, 0x8E7B5C, 0x89775A, **{"from": -0.3}, to=0.22, ragged=0.07, patch=9, share=0.4, vary=0.012,
          roughness=0.35),
    layer(4, 0xB29D77, 0xAE9A75, **{"from": 0.22}, to=0.5, ragged=0.07, patch=9, share=0.4, vary=0.012,
          roughness=0.7),
    layer(5, 0xDAC7A0, 0xD6C39C, **{"from": 0.5}, ragged=0.09, patch=11, share=0.4, vary=0.012),
    # The dune grass, the grass, and the rock wherever it is steep.
    layer(6, 0xB9B56E, 0xA3AB62, **{"from": 2.5}, ragged=0.5, patch=6, share=0.5, vary=0.08),
    layer(7, 0x5C8A3E, 0x4C7C38, **{"from": 3.5}, ragged=0.8, patch=12, share=0.45, vary=0.09),
    layer(8, 0x3F6E31, 0x4A7A36, **{"from": 12}, ragged=4, patch=14, share=0.4, vary=0.1),
    layer(9, 0x7D7468, 0x6D665B, **{"from": -0.5}, slope_from=50, ragged=0.5, patch=6, share=0.5,
          vary=0.08, roughness=0.85),
]


def stand(name, model, at, yaw=0.0, scale=1.0, offset=0.0, lean=0.0, tint=None, **more):
    """A model standing on the ground at `at` (x, z)."""
    return {"name": name, "components": {
        "transform3d.Position": {"x": round(at[0], 2), "z": round(at[1], 2)},
        "transform3d.Rotation": {"yaw": yaw},
        "terrain3d.OnGround": {"offset": offset, "lean": lean},
        "model3d.Model": {"model": model, "scale": scale} | (
            {"red": tint >> 16, "green": tint >> 8 & 255, "blue": tint & 255} if tint else {}), **more}}


# How wide and how tall what stops the player is, by the start of a model's name: trunks, the heart
# of a crown that comes down to the ground, rocks.
STANDING = {
    "palmier_jeune": (0.2, 2.0), "palmier": (0.32, 6.0), "arbre_plage": (0.3, 2.5), "jungle": (1.3, 4.0),
    "rocher_grand_a": (1.0, 1.8), "rocher_grand": (1.0, 1.3), "rocher_a": (0.4, 0.4), "rocher": (0.45, 0.68),
}


def standing(model):
    found = next((size for start, size in STANDING.items() if model.startswith(start)), None)
    return {"radius": found[0], "height": found[1]} if found else {}


def sow(tag, choices, **fields):
    """A Scatter over the whole island, unless told otherwise, and its choices: {model: weight}. Those
    that stand in the way (STANDING) stop the bodies."""
    x, z = fields.pop("at", (0, 0))
    scatter = {"width": SIZE, "depth": SIZE} | fields
    return [
        {"name": tag, "components": {
            "transform3d.Position": {"x": round(x, 2), "z": round(z, 2)},
            "tag.Tag": {"tag": tag}, "scatter3d.Scatter": scatter,
            **({"collision3d.Solid": {}} if any(standing(model) for model in choices) else {})}},
        *({"components": {"scatter3d.Choice": {"scatter": tag, "model": model, "weight": weight} | standing(model)}}
          for model, weight in choices.items())]


def clearing(at, radius, **more):
    return {"components": {"transform3d.Position": {"x": round(at[0], 2), "z": round(at[1], 2)},
                           "scatter3d.Clearing": {"radius": radius} | more}}


def nature():
    """What grows and what lies there, by rules."""
    return [
        *sow("forest", {"jungle_a": 4, "jungle_b": 2, "jungle_c": 3, "jungle_d": 1, "palmier_jeune_a": 0.6,
                        "palmier_jeune_b": 0.6}, grid="forest", spacing=4.0, jitter=0.9,
             scale_low=0.8, scale_high=1.6, offset=0.3, vary=0.8, lod=45, seed=11),
        *sow("palms", {"palmier_a": 1, "palmier_b": 1, "palmier_c": 1, "palmier_d": 1}, grid="palms", spacing=6.5,
             jitter=1, density=0.62, scale_low=0.75, scale_high=1.2, offset=-0.15, yaw=-80, turn=150, vary=0.5,
             lod=40, seed=5),
        # A few stand out of the forest.
        *sow("hill_palms", {"palmier_a": 1, "palmier_b": 1, "palmier_d": 1}, grid="forest", spacing=10, jitter=1,
             density=0.6, scale_low=1.0, scale_high=1.6, yaw=-80, turn=200, vary=0.5, lod=50, seed=6),
        *sow("young_palms", {"palmier_jeune_a": 1, "palmier_jeune_b": 1, "arbre_plage_a": 0.4, "arbre_plage_b": 0.5},
             grid="palms", spacing=9, jitter=1, density=0.45, scale_low=0.8, scale_high=1.3, vary=0.5, lod=30, seed=8),
        # Great ferns fill the edge of the forest and the gaps in it.
        *sow("great_ferns", {"fougere_a": 1, "fougere_b": 1}, **{"from": 3.2}, to=30, slope_to=48, spacing=2.6,
             jitter=1, density=0.6, clump=9, clump_share=0.7, scale_low=2.2, scale_high=4.2, lean=0.3, vary=0.9,
             reach=170, lod=30, seed=15),
        # The low green behind the sand, thick.
        *sow("undergrowth", {"undergrowth_a": 4, "undergrowth_b": 4, "fougere_a": 1.5, "fougere_b": 1.5, "bush_a": 0.7,
                             "bush_b": 0.7},
             **{"from": 2.5}, to=14, slope_to=40, spacing=1.15, jitter=1, density=0.95, clump=7, clump_share=0.8,
             scale_low=0.8, scale_high=2.0, lean=0.6, vary=0.9, reach=130, lod=25, seed=21),
        *sow("dune_grass", {"herbe_dune_a": 1, "herbe_dune_b": 1, "herbe_dune_c": 1}, **{"from": 1.9}, to=3.6,
             spacing=0.9, jitter=1, clump=5, clump_share=0.35, scale_low=0.8, scale_high=1.6, vary=0.6, reach=90,
             lod=20, seed=31),
        # Stones: at the edge of the water, on the slopes, and what the sea brings back.
        *sow("shore_rocks", {"rocher_a": 2, "rocher_b": 2, "rocher_c": 2, "rocher_d": 2, "rocher_grand_a": 0.2,
                             "rocher_grand_b": 0.2, "rocher_grand_c": 0.2},
             **{"from": -1.0}, to=0.25, spacing=2.6, jitter=1, clump=13, clump_share=0.3, scale_low=0.4,
             scale_high=1.0, offset=-0.12, red=118, green=106, blue=108, lean=0.8, vary=0.8, reach=260, lod=40, seed=41),
        *sow("hill_rocks", {"rocher_grand_a": 1, "rocher_grand_b": 1, "rocher_grand_c": 1}, **{"from": 5}, slope_from=30,
             spacing=9, jitter=1, density=0.4, scale_low=0.9, scale_high=2.4, offset=-0.3, lean=0.7, red=150, green=140, blue=136, vary=0.6, lod=50,
             seed=43),
        *sow("shells", {"coquillage_a": 1, "coquillage_b": 2, "coquillage_c": 1, "coquillage_d": 1, "galets_a": 2,
                        "galets_b": 2, "galets_c": 2},
             **{"from": 0.1}, to=2.2, spacing=1.7, jitter=1, density=0.7, scale_low=0.9, scale_high=1.8, lean=1,
             vary=0.4, reach=45, seed=51),
        *sow("flotsam", {"bois_flotte_a": 1, "bois_flotte_b": 1, "bois_flotte_c": 1, "bois_flotte_d": 1},
             **{"from": 0.3}, to=1.5, spacing=9, jitter=1, density=0.4, scale_low=0.8, scale_high=1.6, lean=1, vary=0.5,
             reach=150, lod=30, seed=61),
    ]


DARK = 0x7A6C70  # what the stones of the shore are multiplied by: wet basalt


def steps(name, path, stride=0.62):
    """The footprints of someone who walked along `path` (points x, z)."""
    made, side, left = [], 1, 0.0
    for (ax, az), (bx, bz) in zip(path, path[1:]):
        length = float(np.hypot(bx - ax, bz - az))
        ux, uz = (bx - ax) / length, (bz - az) / length
        while left < length:
            at = (ax + ux * left - uz * 0.11 * side, az + uz * left + ux * 0.11 * side)
            made.append(stand(f"{name}_{len(made)}", "footprint", at, lean=1, offset=0.004,
                              yaw=round(float(np.degrees(np.arctan2(-ux, -uz))) - 8 * side, 1)))
            side, left = -side, left + stride
        left -= length
    return made


def hearth(eye):
    """Where the fire of the camp burns."""
    return (eye[0] - 2.8, eye[1] - 18)


def camp(eye):
    """The castaway's beach: placed by hand around where the player wakes up, looking north."""
    x, z = eye
    wreck = (coast(z - 50, 5) + 1.0, z - 50)
    fire = hearth(eye)
    shelter = (x - 7.3, z - 19.5)
    trunk = {"collision3d.Capsule": {"radius": 0.3, "height": 7}, "collision3d.Solid": {}}
    rock = {"collision3d.Sphere": {"radius": 1.1}, "collision3d.Solid": {}}
    # The camp's near palm can be felled: four blows of the hatchet, then it tips over, lies a
    # moment and is gone, leaving its wood to the walker.
    felled = {
        "strike3d.Sturdy": {"material": "wood", "strength": 8, "fall": 3, "vanish": True,
                            "falling_action": "falling"},
        "strike3d.Yield": {"source": "walker", "field": "rules.Number.value", "amount": 3},
        "tween2d.Track": {"field": "transform3d.Rotation.pitch", "start": "falling", "keys": 4,
                          "t0": 0, "v0": 0, "t1": 30, "v1": -8, "t2": 85, "v2": -86, "t3": 95, "v3": -82},
    }
    return [
        stand("wreck", "epave", wreck, yaw=30, offset=-0.2),
        stand("shelter", "abri_palmes", shelter, yaw=78, scale=1.25),
        stand("fire", "feu_de_camp", fire, lean=1),
        # Two tall palms frame the view.
        stand("palm_near", "palmier_a", (x - 8.6, z - 14), yaw=-75, scale=1.1, offset=-0.1, **trunk, **felled),
        stand("palm_behind", "palmier_c", (x - 11.5, z - 22), yaw=-60, scale=1.2, offset=-0.1, **trunk),
        # On the sand before the player.
        stand("log", "bois_flotte_a", (x + 3.6, z - 7.5), yaw=12, scale=1.7, lean=1),
        stand("coconut", "noix_de_coco_a", (x - 1.3, z - 5.6), yaw=40, scale=1.2),
        stand("coconut_far", "noix_de_coco_c", (x + 0.8, z - 10.5), yaw=200, scale=1.2),
        stand("crate_camp", "debris_a", (x - 3.9, z - 22), yaw=25),
        stand("crate", "debris_a", (coast(z - 24, 1.5), z - 24), yaw=60, lean=1),
        stand("barrel", "debris_b", (coast(z - 14, 1.0), z - 14), yaw=15, lean=1, scale=1.2),
        stand("planks", "debris_c", (coast(z - 11, 2.0), z - 11), yaw=80, lean=1, scale=1.3),
        stand("rope", "debris_d", (coast(z - 30, 4.0), z - 30), yaw=10, lean=1),
        # From the sea to where the player stands, then to the fire.
        *steps("step", [(coast(z - 9, 1.5), z - 9), (x + 1.6, z - 4.5), (x + 0.4, z - 3.2), (x - 0.4, z - 6),
                        (x - 2.2, z - 15)]),
        # Boulders between the camp and the wreck.
        stand("boulder_1", "rocher_grand_a", (coast(z - 33, 6), z - 33), yaw=30, scale=1.0, tint=DARK, **rock),
        stand("boulder_2", "rocher_grand_b", (coast(z - 27, 2.5), z - 27), yaw=140, scale=0.8, tint=DARK, **rock),
        stand("boulder_3", "rocher_grand_c", (coast(z - 38, 8), z - 38), yaw=250, scale=0.9, tint=DARK, **rock),
        clearing(fire, 4.5), clearing(shelter, 4), clearing(wreck, 9, width=22, depth=11),
        clearing((x, z), 3), clearing((x + 3.6, z - 7.5), 2.5),
        # Nothing tall between the player and the view.
        clearing((x - 2, z - 16), 0, width=16, depth=44, scatter="palms"),
        clearing((x - 2, z - 16), 0, width=16, depth=44, scatter="young_palms"),
    ]


def player(start):
    """The one who walks the island, seen from their own eyes (fps3d), the hatchet in hand."""
    return [
        {"name": "walker", "components": {
            "transform3d.Position": {"x": round(start[0], 2), "y": 3, "z": start[1]},
            "transform3d.Velocity": {},
            "tag.Tag": {"tag": "walker"},
            "collision3d.Capsule": {"radius": 0.35, "height": 1.8},
            "collision3d.Contacts": {},
            # North, a little east, as the concept looks. The sea is at 0: waist deep at most.
            "fps3d.Look": {"yaw": -9},
            "fps3d.Walk": {"min_ground": -1.0},
            "rules.Number": {},  # the wood gathered
            "toggle.ActiveBy": {"toggle": "paused", "inverse": True}}},
        {"name": "camera", "components": {
            "transform3d.Position": {},
            "tag.Tag": {"tag": "eye"},
            "camera3d.Camera": {"fov": 62, "near_clip": 0.05, "far_clip": 3000},
            "fps3d.Eye": {"body": "walker", "height": 0.8},
            # The blows go where the eyes look; holding the button chops in rhythm.
            "strike3d.Swing": {"action": "strike", "tool": "hand", "hit_action": "hit", "hold": True,
                               "delay": 0.28, "rest": 0.65, "stop": 0.07, "windup": 0.6, "range": 2.6}}},
        # The tool in hand: its grip where the models' preview holds it.
        {"name": "hand", "components": {
            "tag.Tag": {"tag": "hand"},
            "model3d.Model": {"model": "hachette_pierre_vue", "scale": 0.67},
            "model3d.InView": {"x": 0.28, "y": -0.52, "z": -0.75, "yaw": -16, "pitch": -16, "roll": 3,
                               "fov": 50},
            "strike3d.Edge": {"material": "wood", "power": 2},
            # A blow that lands sends the hand back for an instant (seen wider, it looks farther).
            "rules.OnAction": {"action": "hit", "own": True, "field": "model3d.InView.fov",
                               "value": 9, "add": True},
            "tween2d.Settle": {"field": "model3d.InView.fov", "toward": 50, "rate": 0.16},
            # Low at rest, out of the way of the view; raised while the arm swings, either way.
            "bind.Bind": {"source": "strike3d.Swing.swing", "from": "eye", "target": "model3d.InView.y",
                          "absolute": True, "low": 0, "high": 0.6, "out_low": -0.52, "out_high": -0.4}}},
        # It dips with each step.
        {"name": "hand_dip", "components": {
            "bind.Bind": {"source": "fps3d.Eye.step_dip", "from": "eye", "target": "model3d.InView.z",
                          "onto": "hand", "low": 0, "high": 1, "out_low": -0.75, "out_high": -0.79}}},
        # The arm of the blow (Swing.swing: -0.6 wound up, 1 struck, 0 at rest) turns the hatchet.
        *[{"name": f"hand_{field}", "components": {
            "bind.Bind": {"source": "strike3d.Swing.swing", "from": "eye",
                          "target": f"model3d.InView.{field}", "onto": "hand",
                          "low": -0.6, "high": 1, "out_low": wound, "out_high": struck}}}
          # A side chop: from raised on the right to across the middle. At rest (0) it is 3/8 of
          # the way from wound up to struck.
          for field, wound, struck in (("x", 0.31, 0.22), ("pitch", 5, -50), ("yaw", 4, -50),
                                       ("roll", -18, 38))],
        # Escape pauses the walker and gives the pointer back.
        {"name": "pause", "components": {
            "tag.Tag": {"tag": "paused"},
            "toggle.Toggle": {"action": "menu"}}},
        # On a touch screen: a stick to walk, a finger elsewhere to look, a button to jump.
        {"name": "stick", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 0.0, "anchor_y": 1.0, "offset_x": 180, "offset_y": -180},
            "touch_controls.TouchStick": {"action_x": "move_x", "action_y": "move_y", "radius": 90,
                                          "zone": 170}}},
        {"name": "jump_button", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 1.0, "anchor_y": 1.0, "offset_x": -140, "offset_y": -140},
            "touch_controls.TouchButton": {"action": "jump", "width": 150, "height": 150}}},
        {"name": "strike_button", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 1.0, "anchor_y": 1.0, "offset_x": -320, "offset_y": -140},
            "touch_controls.TouchButton": {"action": "strike", "width": 150, "height": 150}}},
        {"name": "look_zone", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5},
            "touch_controls.TouchDrag": {"action_x": "look_x", "action_y": "look_y", "scale": 0.8,
                                         "width": 4000, "height": 4000}}},
    ]


def scene():
    start = (coast(34.0, 13), 34.0)
    entities = [
        # The sky, the sun and the haze, by the hour (ambiance.py): before anything with a sky.
        *world(),
        {"name": "island", "components": {
            "transform3d.Position": {},
            "terrain3d.Terrain": {"width": SIZE, "depth": SIZE, "cell": CELL, "grid": "heights",
                                  "detail": 0.18, "detail_scale": 5, "noise_from": 1.9, "noise_full": 5},
            "collision3d.Solid": {"friction": 6}}},
        *LAYERS,
        *nature(),
        *camp(start),
        *ambiance(hearth(start), (coast(start[1] - 18), start[1] - 18), (start[0] - 60, start[1] - 18)),
        # A stand-in for the sea.
        {"name": "sea", "components": {
            "transform3d.Position": {"y": -0.5},
            "mesh3d.Box": {"width": 6000, "height": 1, "depth": 6000},
            "mesh3d.Material": {"red": 58, "green": 142, "blue": 150}}},
        *player(start),
    ]
    write_scene("beach", entities)
    manifest()


def manifest():
    """The models of the manifest: this game's own, and those of Ilot's kit that the scene uses, copied
    here (a game only reads its own folder)."""
    own = sorted(path.name for path in (GAME / "models").glob("*.glb"))
    text = (GAME / "scenes" / "beach.json").read_text(encoding="utf-8")
    copies = GAME / "models" / "ilot"
    shutil.rmtree(copies, ignore_errors=True)
    copies.mkdir()
    used = [path for path in sorted((GAME.parent / "ilot" / "models").glob("*.glb"))
            if f'"model": "{path.name.split(".")[0]}"' in text]
    for path in used:
        shutil.copyfile(path, copies / path.name)
    burning(copies / "feu_de_camp.glb")
    lines = [f'"models/{name}"' for name in own] + [f'"models/ilot/{path.name}"' for path in used]
    path = GAME / "game.json"
    before, rest = path.read_text(encoding="utf-8").split('  "models": [\n')
    after = rest.split("\n  ],\n", 1)[1]
    path.write_text(before + '  "models": [\n    ' + ",\n    ".join(lines) + "\n  ],\n" + after, encoding="utf-8",
                    newline="\n")
    print(f"{len(own)} models of its own, {len(used)} of ilot")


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
