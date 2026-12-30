"""Age 1, the last things it makes: the fountain that filters the water of the spring, jars and bricks of fired
clay (held, and in heaps) and the first axe of iron."""

from __future__ import annotations

import math

import numpy as np

from age0 import put
from age0_house import stone
from age1 import PIERRE_DRESSEE, TERRE_CUITE, pot
from common import (CHARBON, CORDE, ECORCE, PIERRE, PIERRE_SOMBRE, PLANCHE, PLANCHE_SOMBRE, POTEAU, SABLE, TAU, M, Model, T,
                    hand, kit, merge, pieces)

TAGS = ("age1",)
EAU_CLAIRE = M("eau_claire", 0x9BD6DE, 0.06, 0.15)
TOILE_ROULEE = M("toile_de_voile", 0xDCD0B4, 0.95)


# ---------------------------------------------------------------------------------------------- the fountain
def ring(g, x: float, y: float, z: float, radius: float, height: float, count: int, deep: float = 0.14):
    """A ring of dressed stones: the wall of a basin."""
    out = []
    for k in range(count):
        a = k * TAU / count
        wide = TAU * radius / count / 2 - 0.006
        block = stone(g, -wide, wide, 0.0, height * g.uniform(0.92, 1.0), -deep / 2, deep / 2, 0.012)
        out.append(block.at(T.translate(x, y, z), T.rotate_y(a), T.translate(0, 0, radius)).shaded(g, 0.16))
    return merge(*out)


def pier(g, x: float, z: float, radius: float, height: float):
    """A round pier of dry stones."""
    courses = max(1, int(round(height / 0.2)))
    out = [ring(g, x, k * height / courses, z, radius - 0.07, height / courses - 0.008, 9, 0.16) for k in range(courses)]
    return merge(*out)


def spout(m, g, a, b, width: float = 0.11) -> None:
    """A wooden gutter from a down to b, full of running water."""
    a, b = np.array(a, float), np.array(b, float)
    side = np.cross(b - a, (0, 1, 0))
    side /= np.linalg.norm(side)
    bed = pieces.beam(a - (0, 0.02, 0), b - (0, 0.02, 0), width, up=(0, 1, 0), height=0.03)
    walls = [pieces.beam(a + side * s * width / 2 + (0, 0.02, 0), b + side * s * width / 2 + (0, 0.02, 0), 0.028)
             for s in (-1, 1)]
    m.add(merge(bed, *walls).shaded(g, 0.15), PLANCHE_SOMBRE)
    m.add(pieces.beam(a + (0, 0.006, 0), b + (0, 0.006, 0), width - 0.035, up=(0, 1, 0), height=0.012), EAU_CLAIRE)


def fall(m, g, a, b, r: float = 0.022) -> None:
    """A thread of water falling from a to b, and its splash."""
    a, b = np.array(a, float), np.array(b, float)
    mid = np.array((a[0] + (b[0] - a[0]) * 0.72, a[1] + (b[1] - a[1]) * 0.3, a[2] + (b[2] - a[2]) * 0.72))
    m.add(pieces.sweep([a, mid, b], (r, r * 0.8, r * 1.15), sides=6), EAU_CLAIRE)
    drops = [pieces.icosphere(g.uniform(0.012, 0.022), 0).moved(b[0] + g.uniform(-0.07, 0.07), b[1] + g.uniform(0.0, 0.05),
                                                                  b[2] + g.uniform(-0.07, 0.07)) for _ in range(8)]
    m.add(merge(*drops), EAU_CLAIRE)


@kit.model("fontaine_filtrante", lods=2, ground=0.05, tags=TAGS + ("batiment", "decor_eau"))
def filtering_fountain(v):
    """The fountain at the spring: the water comes down a wooden gutter through a basin of charcoal, then one of
    sand, and falls clear into a basin of stone at the front (+z). Sockets 'porte' (where one drinks) and
    'arrivee' (where the gutter takes the water of the spring)."""
    g = v.gen
    m = Model("fontaine_filtrante")
    high, mid, low = (-0.72, 1.28, -0.75), (0.28, 0.86, -0.42), (0.1, 0.34, 0.48)
    # two piers of dry stone, each with its bowl: black charcoal in the first, pale sand in the second
    for (x, y, z), fill, material in ((high, "coal", CHARBON), (mid, "sand", SABLE)):
        m.add(pier(g, x, z, 0.42, y - 0.24), PIERRE)
        m.add(pieces.cylinder(0.46, 0.06, 12).moved(x, y - 0.25, z).shaded(g, 0.12), PIERRE_DRESSEE)
        m.add(ring(g, x, y - 0.2, z, 0.36, 0.24, 11, 0.12), PIERRE_DRESSEE)
        m.add(pieces.cylinder(0.32, 0.12, 12).moved(x, y - 0.19, z), material)
        if fill == "coal":
            lumps = [pieces.rock((0.13, 0.09, 0.12), g, points=8)
                     .moved(x + 0.26 * math.sqrt((k + 0.4) / 16) * math.cos(k * 2.4), y - 0.09,
                            z + 0.26 * math.sqrt((k + 0.4) / 16) * math.sin(k * 2.4)).shaded(g, 0.3) for k in range(16)]
            m.add(merge(*lumps), CHARBON)
        else:
            m.add(pieces.lathe([(0.3, 0.0), (0.18, 0.05), (0.0, 0.07)], 12).jittered(0.008, g).moved(x, y - 0.08, z)
                  .shaded(g, 0.1), SABLE)
    # the basin of clear water in front
    m.add(pieces.cylinder(0.66, 0.08, 14).moved(low[0], 0.0, low[2]).shaded(g, 0.12), PIERRE_SOMBRE)
    m.add(ring(g, low[0], 0.06, low[2], 0.58, 0.34, 13), PIERRE_DRESSEE)
    m.add(pieces.cylinder(0.53, 0.03, 16).moved(low[0], low[1] - 0.05, low[2]), EAU_CLAIRE)
    # the water: from the spring into the charcoal, down into the sand, clear into the basin
    start = (-1.75, 1.66, -1.2)
    spout(m, g, start, (high[0] - 0.22, high[1] + 0.14, high[2] - 0.1))
    fall(m, g, (high[0] - 0.22, high[1] + 0.15, high[2] - 0.1), (high[0] - 0.08, high[1] - 0.06, high[2] - 0.04))
    lip = (high[0] + 0.3, high[1] + 0.02, high[2] + 0.12)
    end = (mid[0] - 0.18, mid[1] + 0.12, mid[2] - 0.08)
    spout(m, g, lip, end, 0.09)
    fall(m, g, (end[0], end[1], end[2]), (mid[0] - 0.05, mid[1] - 0.02, mid[2] - 0.02))
    nose = (low[0] + 0.02, mid[1] - 0.22, low[2] - 0.34)
    spout(m, g, (mid[0] - 0.05, mid[1] - 0.13, mid[2] + 0.3), nose, 0.09)
    fall(m, g, nose, (low[0], low[1] - 0.03, low[2] - 0.12), 0.028)
    # the forks that carry the gutter, and two jars set by to be filled
    for x, y, z in ((-1.7, 1.56, -1.18), (-1.25, 1.42, -0.98)):
        m.add(merge(pieces.beam((x, 0.0, z), (x, y, z), 0.07, sides=7), pieces.beam((x, y - 0.06, z), (x - 0.08, y + 0.08, z + 0.03), 0.04),
                    pieces.beam((x, y - 0.06, z), (x + 0.08, y + 0.08, z - 0.03), 0.04)).shaded(g, 0.14), POTEAU)
    put(m.root, pot(g, 0, 0.85), T.translate(0.95, 0.0, 0.55))
    put(m.root, pot(g, 1, 0.9), T.translate(-0.72, 0.0, 0.55))
    m.socket("porte", T.translate(low[0], 0.0, low[2] + 0.95))
    m.socket("arrivee", T.translate(*start))
    return m


# ------------------------------------------------------------------------------------------ jars and bricks
def brick(g):
    return pieces.box(0.22, 0.075, 0.11, bevel=0.01).jittered(0.005, g).shaded(g, 0.26)


@kit.model("jarre", seed=7701, tags=TAGS + ("ressource",))
def jar_held(v):
    """A jar of fired clay with its lid, to carry: 0.4 m. socket_grip is its belly."""
    m = Model("jarre")
    put(m.root, pot(v.gen, 0, 0.75))
    m.socket("grip", T.translate(0.0, 0.16, 0.0))
    return m


@kit.model("jarre_vue", ground=None, seed=7701, tags=TAGS + ("outil", "vue_fps"))
def jar_view(v):
    """A jar in the player's right hand, the fingers closed round its neck: nodes 'outil' and 'main'."""
    s = 0.62
    m = Model("jarre_vue")
    put(m.child("outil"), pot(v.gen, 0, s))
    put(m.child("main"), hand(v.gen, 0.085 * s, 0.425 * s, thumb_to=105.0))
    m.socket("grip", T.translate(0.0, 0.425 * s, 0.0), T.rotate_y(math.pi / 2))
    return m


@kit.model("brique", seed=7702, tags=TAGS + ("ressource",))
def brick_held(v):
    """A brick of fired clay. socket_grip is the hand."""
    m = Model("brique")
    m.add(brick(v.gen), TERRE_CUITE)
    m.socket("grip", T.translate(0.0, 0.035, 0.0))
    return m


@kit.model("tas_jarres", variants=3, seed=7703, tags=TAGS + ("ressource",))
def jar_heap(v):
    """Jars put by: a (two), b (five), c (ten, on two rows of boards)."""
    from age1_village import jar            # here: the village builds with the things of this module
    g = v.gen
    m = Model("tas_jarres")
    spots = [(-0.22, 0, 0.0), (0.22, 0, 0.06), (0.0, 0, -0.38), (-0.45, 0, -0.34), (0.46, 0, -0.3), (-0.65, 0, 0.05),
             (0.66, 0, 0.1), (-0.25, 0, -0.74), (0.22, 0, -0.72), (0.02, 0, 0.42)]
    for k, (x, y, z) in enumerate(spots[:(2, 5, 10)[v.index]]):
        put(m.root, jar(g, g.uniform(0.85, 1.15)), T.translate(x, y, z))
    return m.rest()


@kit.model("tas_briques", variants=3, seed=7704, tags=TAGS + ("ressource",))
def brick_heap(v):
    """Bricks stacked crosswise: a (small), b, c (large)."""
    g = v.gen
    m = Model("tas_briques")
    layers, along = ((2, 3), (4, 4), (6, 5))[v.index]
    bricks = []
    for layer in range(layers):
        for k in range(along - (layer == layers - 1)):
            offset = (k - (along - 1) / 2) * 0.125
            for j in (-1, 1):
                if layer % 2:
                    at = T.compose(T.translate(offset * 1.0, 0.0375 + layer * 0.078, j * 0.118), T.rotate_y(math.pi / 2))
                else:
                    at = T.translate(j * 0.118, 0.0375 + layer * 0.078, offset)
                plain = pieces.box(0.23, 0.075, 0.11).jittered(0.003, g).shaded(g, 0.22)     # no bevel: there are many
                bricks.append(plain.moved(0, -0.0375, 0).transformed(at))
    m.add(merge(*bricks), TERRE_CUITE)
    return m.rest()


# ------------------------------------------------------------------------------------------------- the axe
FER_GRIS = M("fer_gris", 0x7E868E, 0.45)
FIL_CLAIR = M("fil_affute", 0xE6ECF0, 0.25, emissive=0x2A3036)


def axe_parts(v) -> list:
    """The first axe of iron standing on y = 0: a straight peeled haft, a forged head with its eye, the edge
    ground bright, a wooden wedge on top. The edge is towards +x."""
    g = v.gen
    t = np.linspace(0, 1, 11)
    path = np.stack((0.016 * np.sin(t * math.pi * 1.2) - 0.004 * t, 0.56 * t, np.zeros_like(t)), axis=1)
    radii = 0.019 * np.array((1.4, 1.12, 1.0, 0.98, 0.96, 0.96, 0.98, 1.0, 1.08, 1.12, 1.0))
    haft = pieces.sweep(path, radii, sides=9).painted((1.45, 1.28, 1.05)).shaded(g, 0.06)
    y = 0.49
    eye = pieces.hull([(x, y + yy, z) for x, zz in ((-0.042, 0.022), (0.036, 0.026)) for yy in (-0.045, 0.045) for z in (-zz, zz)])
    cheek = pieces.hull([(x, y + dy, z) for x, dy, t in ((0.036, -0.045, 0.026), (0.036, 0.045, 0.026), (0.112, -0.088, 0.01),
                                                         (0.112, 0.064, 0.01)) for z in (-t, t)])
    rim = [(0.112, y - 0.088), (0.15, y - 0.112), (0.174, y - 0.06), (0.182, y - 0.008), (0.172, y + 0.046),
           (0.148, y + 0.088), (0.112, y + 0.064)]
    edge = pieces.hull([(x, yy, z) for x, yy in rim for z in ((-0.002, 0.002) if x > 0.12 else (-0.01, 0.01))])
    poll = pieces.hull([(x, y + yy, z) for x in (-0.062, -0.042) for yy in (-0.032, 0.032) for z in (-0.02, 0.02)])
    wedge = pieces.box(0.03, 0.02, 0.012).moved(-0.004, 0.556, 0)
    wrap = [pieces.torus(0.021, 0.0055, 9, 4).at(T.translate(float(np.interp(yy, path[:, 1], path[:, 0])), yy, 0),
                                                T.rotate_z(0.18)) for yy in np.arange(0.045, 0.19, 0.012)]
    return [(haft, ECORCE), (merge(eye, cheek, poll).shaded(g, 0.1), FER_GRIS), (edge, FIL_CLAIR),
            (wedge, PLANCHE), (merge(*wrap).shaded(g, 0.2), PLANCHE_SOMBRE)]


@kit.model("hache_fer", ground=0.03, seed=7801, tags=TAGS + ("outil",))
def iron_axe(v):
    """The first axe of iron. socket_grip is the hand."""
    m = Model("hache_fer")
    put(m.root, axe_parts(v))
    m.socket("grip", T.translate(0.006, 0.12, 0), T.rotate_y(math.pi / 2))
    return m


@kit.model("hache_fer_vue", ground=None, seed=7801, tags=TAGS + ("outil", "vue_fps"))
def iron_axe_view(v):
    """The iron axe in the player's right hand, in first person: nodes 'outil' and 'main'. Placed and struck as
    hachette_pierre_vue."""
    m = Model("hache_fer_vue")
    strike = T.rotate_y(math.radians(100))
    put(m.child("outil"), axe_parts(v), strike)
    put(m.child("main"), hand(v.gen, 0.0315, 0.12), T.translate(*T.apply(strike, np.array(((0.009, 0.0, 0.0),)))[0]))
    m.socket("grip", T.translate(0.008, 0.12, 0), T.rotate_y(math.pi / 2))
    return m


# -------------------------------------------------------------------------------------------------- sail cloth
def cloth_roll(g, length: float = 0.62, radius: float = 0.095, sides: int = 14) -> list:
    """A length of sail cloth rolled up along x and tied twice, lying on y = 0."""
    body = pieces.lathe([(0.0, 0.0), (radius * 0.9, 0.0), (radius, 0.03), (radius * 0.96, length / 2), (radius, length - 0.03),
                         (radius * 0.9, length), (0.0, length)], sides)
    body = body.at(T.translate(length / 2, radius, 0), T.rotate_z(math.pi / 2)).shaded(g, 0.07)
    turns = []
    for x in (-length / 2 - 0.002, length / 2 + 0.002):
        turns += [pieces.torus(radius * f, 0.006, sides, 3).at(T.translate(x, radius, 0), T.rotate_z(math.pi / 2))
                  for f in ((0.36, 0.68) if sides > 10 else (0.55,))]
    edge = pieces.hull([(x, radius + dy, z) for x in (-length / 2 + 0.01, length / 2 - 0.01)
                        for dy, z in ((-0.035, radius + 0.004), (-0.09, radius + 0.035), (-0.072, radius + 0.004))])
    ties = [pieces.torus(radius + 0.006, 0.012, sides, 5 if sides > 10 else 3).at(T.translate(x, radius, 0), T.rotate_z(math.pi / 2))
            for x in (-length * 0.27, length * 0.27)]
    return [(merge(body, edge), TOILE_ROULEE), (merge(*turns).painted((0.7, 0.68, 0.62)), TOILE_ROULEE),
            (merge(*ties).shaded(g, 0.12), CORDE)]


@kit.model("toile_voile", seed=7901, tags=TAGS + ("ressource",))
def sail_cloth(v):
    """Sail cloth unhooked from a wreck, rolled and tied: to carry. socket_grip is its middle."""
    m = Model("toile_voile")
    put(m.root, cloth_roll(v.gen))
    m.socket("grip", T.translate(0.0, 0.095, 0.0))
    return m


@kit.model("tas_toiles_voile", variants=3, seed=7902, tags=TAGS + ("ressource",))
def sail_cloth_heap(v):
    """Rolls of sail cloth put by: a (one), b (three), c (six)."""
    g = v.gen
    m = Model("tas_toiles_voile")
    spots = ((0.0, 0.0), (0.21, 0.0), (-0.21, 0.0), (0.105, 0.165), (-0.105, 0.165), (0.0, 0.33))
    for z, y in spots[:(1, 3, 6)[v.index]]:
        put(m.root, cloth_roll(g, g.uniform(0.56, 0.68), sides=6), T.translate(g.uniform(-0.03, 0.03), y, z))
    return m.rest()
