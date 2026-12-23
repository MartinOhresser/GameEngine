#!/usr/bin/env python3
"""The models of games/ile3d that no other kit has: what covers a hill seen from its foot, and what a
felled palm leaves.

    python3 games/ile3d/tools/make_models.py      # needs numpy (WSL); writes models/*.glb
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

GAME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GAME.parent.parent))

from tools.modelkit import Kit, Material, Model, merge, pieces  # noqa: E402
from tools.modelkit import transform as T  # noqa: E402

TAU = 2 * math.pi
kit = Kit("ile3d", GAME / "models")

# Four greens: a forest of one green looks like one plant. Clear and cold, as a low sun is orange: a
# dark or a yellow green turns brown under it.
LEAVES = [Material(f"leaves_{i}", color, roughness=0.85, tint=True, through=0.35)
          for i, color in enumerate((0x5C9E48, 0x72B056, 0x4C9660, 0x7BAA58))]
LOW = [Material(f"low_{i}", color, roughness=0.85, tint=True, double_sided=True, through=0.35)
       for i, color in enumerate((0x7DB554, 0x64A24C))]
PRINT = Material("wet_print", 0xA8936E, roughness=0.8)
BARK = Material("palm_bark", 0x966C48, roughness=0.9)
CUT = Material("cut_wood", 0xE2C08E, roughness=0.8)
HEART = Material("heart_wood", 0xC1935C, roughness=0.8)


def sprays(gen, count, radius, size, low=-0.27):
    """Leaves that stick out of a crown `radius` wide, from its top down to `low` (-1: right under it),
    drooping."""
    leaves = []
    for k in range(count):
        # Evenly around (golden angle), from the top down.
        a, up = 2.4 * k + gen.uniform(-0.3, 0.3), 0.98 - (0.98 - low) * (k + 0.5) / count
        flat = math.sqrt(max(0.0, 1 - up * up))
        out = np.array((flat * math.cos(a), up, flat * math.sin(a)))
        length = size * gen.uniform(0.8, 1.3)
        leaf = pieces.cone(length * 0.42, length, 3, start=gen.uniform(0, TAU))
        way = out + np.array((0.0, gen.uniform(-0.75, 0.0), 0.0))
        place = out * np.array((radius, radius * 0.86, radius)) * gen.uniform(0.72, 0.9)
        leaves.append(leaf.transformed(T.compose(T.translate(*place),
                                                 T.align((0, 1, 0), way / np.linalg.norm(way)))))
    return leaves


@kit.model("jungle", variants=4, lods=3, ground=3.0)
def jungle(v):
    """The crown of a jungle tree: a dark heart and the sprays of leaves that hide it."""
    g = v.gen
    heart = pieces.blob(2.2, g, subdivisions=v.detail(2, 1, 0), lumpiness=0.3, squash=0.86)
    heart = heart.painted((0.6, 0.68, 0.62)).transformed(T.scale(v.detail(1.0, 1.0, 1.1)))
    leaves = sprays(g, v.detail(190, 38, 11), 2.45, v.detail(0.82, 1.5, 2.4), v.detail(-0.85, -0.5, -0.27))
    crown = merge(heart, *leaves).moved(0, 1.6, 0)
    return Model("jungle").add(crown.shaded(g, 0.3), LEAVES[v.index])


@kit.model("undergrowth", variants=2, lods=2, ground=0.3)
def undergrowth(v):
    """A low plant: broad leaves that rise from one foot and bend over, longer ones outside."""
    g = v.gen
    leaves = []
    count = v.detail(13, 7)
    for k in range(count):
        out = 1 - k / count
        length = g.uniform(0.6, 0.8) + 0.45 * out
        leaf = pieces.blade(length, v.detail(0.34, 0.5) * g.uniform(0.8, 1.2), bend=0.35 + 0.75 * out,
                            segments=v.detail(3, 2))
        leaves.append(leaf.transformed(T.compose(T.rotate_y(2.4 * k + g.uniform(-0.3, 0.3)),
                                                 T.rotate_z(-0.25 - 0.45 * out))))
    return Model("undergrowth").add(merge(*leaves).shaded(g, 0.35), LOW[v.index])


@kit.model("bush", variants=2, lods=2, ground=0.6)
def bush(v):
    """A round bush of leaves as wide as a man is tall."""
    g = v.gen
    heart = pieces.blob(0.62, g, subdivisions=v.detail(1, 0), lumpiness=0.25, squash=0.8).painted((0.6, 0.68, 0.62))
    leaves = sprays(g, v.detail(80, 18), 0.7, v.detail(0.3, 0.62))
    return Model("bush").add(merge(heart, *leaves).moved(0, 0.42, 0).shaded(g, 0.3), LEAVES[v.index])


@kit.model("footprint", ground=0.02)
def footprint(v):
    """The print of a bare foot: a darker patch of sand, seen from above."""
    outline = [(-0.035, 0.13), (-0.045, 0.09), (-0.03, 0.02), (-0.055, -0.07), (-0.05, -0.13), (-0.015, -0.155),
               (0.03, -0.14), (0.05, -0.08), (0.035, 0.02), (0.045, 0.09), (0.03, 0.13)]
    foot = pieces.extrude(outline, 0.004)
    return Model("footprint").add(foot, PRINT)


def cut(y, radius):
    """A sawn face seen at y: the pale wood and the darker heart."""
    return (pieces.cylinder(radius, 0.012, 9).moved(0, y - 0.006, 0),
            pieces.cylinder(radius * 0.4, 0.018, 7).moved(0, y - 0.009, 0))


@kit.model("rondin", ground=None)
def log(v):
    """A length of palm trunk, along y around its middle, cut at both ends."""
    bark = pieces.cylinder(0.23, 1.3, 9, caps=True).moved(0, -0.65, 0)
    made = Model("rondin").add(bark.shaded(v.gen, 0.18), BARK)
    for end in (-0.65, 0.65):
        face, heart = cut(end, 0.19)
        made.add(face, CUT).add(heart, HEART)
    return made


@kit.model("souche")
def stump(v):
    """What a felled palm leaves: the flared foot of its trunk, its cut face on top."""
    bark = pieces.lathe([(0.36, 0.0), (0.255, 0.28), (0.245, 0.65)], 9)
    face, heart = cut(0.65, 0.21)
    return Model("souche").add(bark.shaded(v.gen, 0.18), BARK).add(face, CUT).add(heart, HEART)


if __name__ == "__main__":
    sys.exit(kit.main())
