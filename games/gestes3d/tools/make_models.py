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
from common import CORDE, POTEAU, Model, T, hand, merge, pieces  # noqa: E402
from modelkit.kit import Kit  # noqa: E402

kit = Kit("gestes3d", GAME / "models")

ROD, HANDLE = 2.3, 0.62  # the length of the whole rod, and of what is not drawn as a cord


@kit.model("hatchet", ground=None, tags=("tool", "in_view"))
def hatchet(v):
    """The stone hatchet in the right hand. Its edge is modelled towards +x: it is turned around
    its haft to face what is struck."""
    m = Model("hatchet")
    put(m.child("tool"), hatchet_parts(v), T.rotate_y(math.radians(100)))
    put(m.child("hand"), hand(v.gen, 0.0262, 0.12), T.translate(0.014, 0, 0))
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
    put(m.child("hand"), hand(g, 0.0245, 0.17))
    return m


if __name__ == "__main__":
    sys.exit(kit.main())
