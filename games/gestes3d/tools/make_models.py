"""Builds what is held in view in gestes3d into games/gestes3d/models (.glb files and models.json),
from the pieces of the models of Ilot (games/ilot/tools/models).

    python3 games/gestes3d/tools/make_models.py            # write
    python3 games/gestes3d/tools/make_models.py --check    # compare without writing

numpy is needed (on Windows, run it in WSL). See docs/adr/0020-modeles-generes.md.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

GAME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GAME.parent / "ilot" / "tools" / "models"))

from age0_camp import BAMBOU, BAMBOU_NOEUD, hatchet_parts  # noqa: E402
from age0 import put  # noqa: E402
from common import (CORDE, PEAU, PLAYER_SKIN, POTEAU, SKINS, VETEMENT, M, Model, T, hand, lin, merge,  # noqa: E402
                    pieces)
from modelkit.kit import Kit  # noqa: E402

kit = Kit("gestes3d", GAME / "models")

ROD, HANDLE = 2.3, 0.62  # the length of the whole rod, and of what is not drawn as a cord


@kit.model("hatchet", ground=None, tags=("tool", "in_view"))
def hatchet(v):
    """The stone hatchet in the right hand. Its edge is modelled towards +x: it is turned around
    its haft to face what is struck."""
    m = Model("hatchet")
    strike = T.rotate_y(math.radians(100))
    put(m.child("tool"), hatchet_parts(v), strike)
    # The haft is bent: the hand goes where it is at the grip, turned with it.
    put(m.child("hand"), hand(v.gen, 0.028, 0.12), T.translate(*T.apply(strike, np.array(((0.0172, 0.0, 0.0),)))[0]))
    return m


@kit.model("rod_handle", ground=None, tags=("tool", "in_view"))
def rod_handle(v):
    """The lower part of a fishing rod in the right hand: the cane, its wrapped grip and the stick
    the line is wound on. The rest of the cane bends: a cord draws it, from the top of this one."""
    g = v.gen
    m = Model("rod_handle")
    thick = [0.021 * (1 - 0.68 * y / ROD) for y in (0, HANDLE)]
    cane = pieces.sweep([(0, 0, 0), (0, HANDLE / 2, 0), (0, HANDLE, 0)],
                        (thick[0], sum(thick) / 2, thick[1]), sides=8).shaded(g, 0.07)
    knots = [pieces.torus(0.021, 0.005, 9, 4).moved(0, y, 0) for y in (0.34, HANDLE - 0.004)]
    grip = [pieces.torus(0.0225, 0.0062, 9, 4).at(T.translate(0, 0.055 + k * 0.0125, 0), T.rotate_z(0.12))
            for k in range(19)]
    reel = [pieces.beam((-0.065, 0.5, 0.026), (0.065, 0.5, 0.026), 0.016, sides=6)]
    reel += [pieces.beam((x, 0.472, 0.026), (x, 0.528, 0.026), 0.012, sides=5) for x in (-0.05, 0.05)]
    wound = pieces.cylinder(0.024, 0.075, 10).at(T.translate(0.0375, 0.5, 0.026), T.rotate_z(np.pi / 2))
    put(m.child("tool"), [(cane, BAMBOU), (merge(*knots), BAMBOU_NOEUD), (merge(*grip).shaded(g, 0.18), CORDE),
                          (merge(*reel).shaded(g, 0.1), POTEAU), (wound.shaded(g, 0.1), CORDE)])
    put(m.child("hand"), hand(g, 0.028, 0.17))
    return m


@kit.model("notebook", ground=None, tags=("tool", "in_view"))
def notebook(v):
    """An open notebook lying on the left hand, its pages up: the thumb holds the left page, the
    fingers are under the cover. Its far edge is towards -z, the forearm leaves towards +z."""
    g = v.gen
    m = Model("notebook")
    wide, deep = 0.15, 0.215  # of one page
    cover, pages, ink = M("notebook_cover", 0x6E3A22, 0.6), M("notebook_pages", 0xE9DCB8, 0.9), M("notebook_ink", 0x4A3B2C, 0.9)
    leather, paper, lines = [pieces.box(0.026, 0.01, deep + 0.012, bevel=0.003)], [], []
    for side in (-1, 1):
        tilt = T.rotate_z(side * 0.09)  # the pages rise a little away from the spine
        leather.append(pieces.box(wide + 0.008, 0.007, deep + 0.012, bevel=0.002).moved(side * (wide / 2 + 0.006), 0, 0).at(tilt))
        paper.append(pieces.box(wide, 0.011, deep, bevel=0.002).moved(side * (wide / 2 + 0.002), 0.006, 0).at(tilt))

    def line(side, *points):
        """A stroke of ink along points (across the page from the spine, towards the far edge)."""
        for (a, b), (c, d) in zip(points, points[1:]):
            lines.append(pieces.beam((side * a, 0.0178, -b), (side * c, 0.0178, -d), 0.0014, sides=4).at(T.rotate_z(side * 0.09)))

    for k in range(6):  # a page of writing
        line(-1, (0.022, 0.08 - k * 0.019), (0.128 - 0.035 * (k % 3 == 2), 0.08 - k * 0.019))
    # The plan of a hut: its roof, its walls, its door and its ground.
    line(1, (0.022, 0.03), (0.077, 0.082), (0.132, 0.03), (0.022, 0.03))
    line(1, (0.036, 0.03), (0.036, -0.045), (0.118, -0.045), (0.118, 0.03))
    line(1, (0.066, -0.045), (0.066, 0.0), (0.09, 0.0), (0.09, -0.045))
    line(1, (0.022, -0.066), (0.132, -0.066))
    put(m.child("tool"), [(merge(*leather).shaded(g, 0.06), cover), (merge(*paper), pages), (merge(*lines), ink)])

    edge = -wide - 0.006
    flesh = [pieces.icosphere(1.0, 1).at(T.scale(0.036, 0.017, 0.05)).at(T.translate(edge + 0.004, -0.026, 0.045)),
             # the ball of the thumb, that the edge of the book rests against
             pieces.icosphere(1.0, 1).at(T.scale(0.024, 0.024, 0.044)).at(T.translate(edge - 0.018, -0.012, 0.074))]
    for k in range(4):
        z, thick = 0.066 - k * 0.0215, 0.0113 - 0.0008 * abs(k - 2)
        flesh.append(pieces.sweep([(edge, -0.03, z), (edge + 0.04, -0.025, z - 0.006), (edge + 0.075, -0.019, z - 0.012),
                                   (edge + 0.1, -0.015, z - 0.016)], [thick * f for f in (1.1, 1.05, 0.95, 0.75)], sides=6))
    flesh.append(pieces.sweep([(edge - 0.018, -0.012, 0.075), (edge - 0.016, 0.01, 0.052), (edge - 0.001, 0.029, 0.034),
                               (edge + 0.025, 0.033, 0.018), (edge + 0.045, 0.031, 0.008)],
                              (0.023, 0.019, 0.0145, 0.013, 0.0095), sides=6))
    wrist, way = np.array((edge - 0.004, -0.026, 0.085)), np.array((-0.3, 0.0, 0.95))
    way /= np.linalg.norm(way)
    flesh.append(pieces.sweep([wrist - way * 0.015, wrist + way * 0.07, wrist + way * 0.27], (0.027, 0.03, 0.044),
                              sides=9, scale_xy=(1.0, 0.82)))
    cuff = [wrist + way * d for d in (0.19, 0.3, 0.46)]
    arm = merge(pieces.sweep(cuff, (0.052, 0.058, 0.068), sides=9, scale_xy=(1.0, 0.85)),
                pieces.sweep([cuff[0] - way * 0.012, cuff[0] + way * 0.022], 0.058, sides=9, scale_xy=(1.0, 0.85)))
    put(m.child("hand"), [(merge(*flesh).painted(lin(SKINS[PLAYER_SKIN])).shaded(g, 0.05), PEAU),
                          (arm.painted(lin(0xD8CCB0)).shaded(g, 0.09), VETEMENT)])
    return m


if __name__ == "__main__":
    sys.exit(kit.main())
