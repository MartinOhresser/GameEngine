"""A small kit that shows how modelkit is used: a crate, a barrel, a stone, a tree and a hut.

    python3 tools/modelkit/examples/demo_kit.py --out build/modelkit-demo
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from modelkit import Kit, Material, Model, T, merge, noise, pieces  # noqa: E402

kit = Kit("demo", Path(__file__).resolve().parents[3] / "build" / "modelkit-demo")

WOOD = Material("bois", 0x8A6444, roughness=0.8)
DARK = Material("bois_sombre", 0x4E3524, roughness=0.85)
IRON = Material("fer", 0x5A5652, roughness=0.45, metallic=0.7)
STONE = Material("pierre", 0x8A8277, roughness=0.9)
LEAF = Material("feuillage", 0x4C7C3A, roughness=0.8, tint=True)
THATCH = Material("chaume", 0xB89654, roughness=0.95)


@kit.model("caisse", variants=2)
def caisse(v):
    """A crate of planks with a frame."""
    s = v.gen.uniform(0.6, 0.9)
    m = Model("caisse")
    m.add(pieces.box(s, s, s, bevel=0.015).shaded(v.gen, 0.15), WOOD)
    for y in (0.0, s - 0.06):
        for a in range(4):
            rot = T.rotate_y(a * math.pi / 2)
            m.add(pieces.box(s + 0.02, 0.06, 0.04), DARK, rot, T.translate(0, y, s / 2 - 0.01))
    return m


@kit.model("tonneau", lods=2)
def tonneau(v):
    """A barrel: a lathe profile and two iron hoops."""
    sides = v.sides(14)
    m = Model("tonneau")
    m.add(pieces.lathe([(0.3, 0.0), (0.36, 0.25), (0.38, 0.45), (0.36, 0.65), (0.3, 0.9)], sides).shaded(v.gen, 0.1), WOOD)
    for y, r in ((0.16, 0.345), (0.74, 0.345)):
        m.add(pieces.torus(r, 0.018, sides, 4), IRON, T.translate(0, y, 0))
    return m


@kit.model("rocher", variants=3, lods=2)
def rocher(v):
    """A faceted stone."""
    size = v.gen.uniform((0.8, 0.4, 0.6), (1.6, 0.9, 1.2))
    return Model("rocher").add(pieces.rock(size, v.gen, points=v.detail(26, 14)).shaded(v.gen, 0.12), STONE)


@kit.model("arbre", variants=2, lods=2)
def arbre(v):
    """A broadleaf tree grown by rules, with lumpy canopies at its tips."""
    wood, tips = pieces.branches(v.gen, height=2.2, radius=0.16, levels=2, sides=v.sides(7))
    m = Model("arbre").add(wood, DARK)
    crowns = [pieces.blob(0.9 * size / 1.3, v.gen, subdivisions=v.detail(1, 0)).moved(*pos) for pos, size in tips]
    return m.add(merge(*crowns).shaded(v.gen, 0.2), LEAF)


@kit.model("hutte")
def hutte(v):
    """A round hut with a thatched cone roof and a door socket."""
    m = Model("hutte")
    m.add(pieces.cylinder(1.6, 1.8, 12).shaded(v.gen, 0.08), WOOD)
    m.add(pieces.cone(2.1, 2.0, 12).shaded(v.gen, 0.15), THATCH, T.translate(0, 1.6, 0))
    m.add(pieces.box(0.8, 1.4, 0.1), DARK, T.translate(0, 0, 1.6))
    m.socket("porte", T.translate(0, 0, 1.7))
    return m


if __name__ == "__main__":
    sys.exit(kit.main())
