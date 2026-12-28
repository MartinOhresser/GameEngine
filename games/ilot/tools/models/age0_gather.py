"""Age 0: what one picks up and carries (a stick, a coil of rope), and the heaps that grow on a site as
things are brought to it, in three sizes (tas_pierres and tas_planches are in age0_house.py).

Front of every model: +z. What is held in the hand lies along x, so that it is seen lengthwise."""

from __future__ import annotations

import math

import numpy as np

from age0 import ECORCE_CLAIRE
from age0_things import FEUILLE_SOMBRE, broad_leaf, leaf_mix, stick
from age0_tools import log_along_x, sawn_face
from common import BOIS_FLOTTE, CORDE, POTEAU, TAU, Model, T, kit, merge, pieces

TAGS = ("age0",)


@kit.model("baton", ground=0.01, seed=7301, tags=TAGS + ("ressource",))
def baton(v):
    """A stick the sea left: bleached, a little crooked, 0.72 m along x. In the hand, hold it at its
    middle (socket_grip)."""
    g = v.gen
    m = Model("baton")
    y, R = 0.03, 0.027
    main = stick(g, (-0.37, y, -0.012), (0.36, y + 0.004, 0.016), R, 0.011, sides=7, joints=6)
    twigs = [stick(g, (-0.12, y, 0.0), (-0.21, y + 0.012, 0.085), 0.013, 0.004, sides=5, joints=2),
             stick(g, (0.11, y, 0.004), (0.17, y + 0.035, -0.055), 0.01, 0.004, sides=5, joints=2)]
    m.add(merge(main, *twigs), BOIS_FLOTTE)
    m.socket("grip", T.translate(0.02, y, 0.004))
    return m.rest()


@kit.model("corde", ground=0.01, seed=7302, tags=TAGS + ("ressource",))
def corde(v):
    """A coil of rope twisted from leaves, lying flat, 0.3 m across. socket_grip is where the hand takes
    it, on its near side."""
    g = v.gen
    m = Model("corde")
    R, tube = 0.125, 0.0135
    a = np.linspace(0, TAU * 4.6, v.detail(86, 48))
    k = a / a[-1]
    radius = R + 0.018 * np.sin(a * 1.31) + 0.01 * np.sin(a * 0.43 + 2.0)
    path = np.stack((radius * np.cos(a), tube + 0.052 * k + 0.008 * np.sin(a * 1.7), radius * np.sin(a)), axis=1)
    coil = pieces.sweep(path, tube, sides=6)
    coil = coil.painted(lambda c, n: (1.0, 1.0, 1.0) if math.sin(math.atan2(c[2], c[0]) * 38 + c[1] * 300) > 0
                        else (0.8, 0.77, 0.7))
    tail = pieces.sweep(pieces.curve([tuple(path[-1]), (R + 0.04, 0.06, 0.06), (R + 0.075, tube, 0.13),
                                      (R + 0.02, tube, 0.2)], 5), tube * 0.9, sides=6)
    wrap = [pieces.torus(0.044, 0.008, 10, 4).at(T.translate(-R - 0.002, 0.045, z), T.rotate_x(math.pi / 2))
            for z in (-0.016, 0.0, 0.016)]
    m.add(merge(coil, tail).shaded(g, 0.08), CORDE)
    m.add(merge(*wrap).painted((0.66, 0.6, 0.5)), CORDE)
    m.socket("grip", T.translate(0.0, 0.045, R))
    return m.rest()


@kit.model("rondin", ground=0.01, seed=7306, tags=TAGS + ("ressource",))
def rondin(v):
    """One log to hold in the hand, 0.68 m along x, its bark lighter than a felled trunk's so that no side
    of it goes black close to the eye. The measures of buches_b, turned across: the same scale holds it."""
    g = v.gen
    m = Model("rondin")
    L, R, sides = 0.68, 0.095, v.sides(10)
    bark = pieces.cylinder(R, L, sides, caps=False)
    bark = bark.painted(lambda c, n: (1.0, 1.0, 1.0) if math.sin(math.atan2(c[2], c[0]) * 11) > 0.2 else (0.8, 0.78, 0.76))
    m.add(bark.shaded(g, 0.12), ECORCE_CLAIRE, T.compose(T.translate(L / 2, R, 0), T.rotate_z(math.pi / 2)))
    for end, way in ((-L / 2, math.pi / 2), (L / 2, -math.pi / 2)):
        face = T.compose(T.translate(end, R, 0), T.rotate_z(way))
        for mesh, material in sawn_face(R * 0.97, sides):
            m.add(mesh, material, face)
    # Its right end comes a little forward: seen from across, it would only show a dark flank.
    turn = T.compose(T.translate(0, R, 0), T.rotate_y(-0.6), T.translate(0, -R, 0))
    m.root.parts = [(mesh.transformed(turn), material) for mesh, material in m.root.parts]
    m.socket("grip", T.translate(0, R, 0))
    return m.rest()


@kit.model("tas_batons", variants=3, ground=0.02, seed=7303, tags=TAGS + ("ressource",))
def tas_batons(v):
    """Sticks brought together, in three sizes: a (small), b, c (large), about 1.1 m along x."""
    g = v.gen
    m = Model("tas_batons")
    wood, pale = [], []
    for layer, count in enumerate(((3, 2), (5, 4, 2), (8, 7, 5, 3))[v.index]):
        for k in range(count):
            z = (k - (count - 1) / 2) * 0.062 + g.uniform(-0.012, 0.012)
            y = 0.028 + layer * 0.048
            half, shift, skew = g.uniform(0.45, 0.58), g.uniform(-0.09, 0.09), g.uniform(-0.04, 0.04)
            one = stick(g, (shift - half, y, z - skew), (shift + half, y + g.uniform(0, 0.012), z + skew),
                        g.uniform(0.022, 0.03), 0.018, sides=5, joints=4)
            (pale if (layer + k) % 3 == 0 else wood).append(one)
    m.add(merge(*wood), POTEAU)
    m.add(merge(*pale), BOIS_FLOTTE)
    return m.rest()


@kit.model("tas_rondins", variants=3, ground=0.02, seed=7304, tags=TAGS + ("ressource",))
def tas_rondins(v):
    """Logs brought together, in three sizes: a (two), b (five), c (nine), about 1 m along x."""
    g = v.gen
    m = Model("tas_rondins")
    R = 0.105
    for layer, count in enumerate(((2,), (3, 2), (4, 3, 2))[v.index]):
        for k in range(count):
            z = (k - (count - 1) / 2) * R * 2.04
            r = R * g.uniform(0.92, 1.05)
            log_along_x(m, g, (g.uniform(-0.06, 0.06), R + layer * R * 1.74, z), g.uniform(0.88, 1.04), r, v.sides(9))
    return m.rest()


@kit.model("tas_feuilles", variants=3, ground=0.06, seed=7305, tags=TAGS + ("ressource",))
def tas_feuilles(v):
    """Broad leaves heaped up, in three sizes: a (small), b, c (large, 1.6 m across)."""
    g = v.gen
    m = Model("tas_feuilles")
    R, H, count = ((0.36, 0.13, 30), (0.55, 0.27, 70), (0.76, 0.46, 130))[v.index]
    core = pieces.blob(1.0, g, subdivisions=1, lumpiness=0.2).at(T.scale(R * 0.66, H * 0.72, R * 0.66))
    m.add(core.shaded(g, 0.1), FEUILLE_SOMBRE)
    leaves = []
    for k in range(count):
        # spread over the dome, more of them low than at the top
        r, a = math.sqrt(g.uniform(0.0, 1.0)), k * 2.39996 + g.uniform(-0.3, 0.3)
        out = np.array((math.cos(a), 0.0, math.sin(a)))
        at = out * (r * R * 0.72) + (0.0, H * (1.0 - r * r * 0.85) * g.uniform(0.8, 1.08), 0.0)
        side = np.array((-out[2], 0.0, out[0]))
        way = out + side * g.uniform(-0.9, 0.9) + (0.0, g.uniform(-0.55, 0.05) * r, 0.0)
        up = np.array((0.0, 1.0, 0.0)) + out * r * 0.8
        length = g.uniform(0.24, 0.34)
        leaves.append(broad_leaf(at, way, up, length, length * g.uniform(0.55, 0.68), droop=g.uniform(0.02, 0.14)))
    leaf_mix(m, g, leaves)
    return m.rest()
