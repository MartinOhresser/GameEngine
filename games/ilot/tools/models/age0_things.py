"""Age 0, what is gathered and brought to a site, and what is made of it with bare hands: sticks, rope,
heaps that grow, the shelter of sticks and leaves.

Front of every model: +z (glTF's convention)."""

from __future__ import annotations

import math

import numpy as np

from common import (BOIS_FLOTTE, CORDE, EAU_DOUCE, ECORCE, NOIX, PALME, PALME_SECHE, POTEAU, TAU, M, Mesh, Model, T,
                    kit, merge, pieces)

TAGS = ("age0",)

# The broad leaves of the island: what is picked, carried, heaped and laid on a roof.
FEUILLE_VERTE = M("feuille_verte", 0x5E9140, 0.8, double_sided=True, tint=True, through=0.35)
FEUILLE_SOMBRE = M("feuille_sombre", 0x3F7236, 0.8, double_sided=True, tint=True, through=0.3)
FEUILLE_JAUNE = M("feuille_jaune", 0x9AA046, 0.82, double_sided=True, through=0.35)


def stick(g, a, b, radius: float, bend: float = 0.025, sides: int = 5, joints: int = 4) -> Mesh:
    """A branch from a to b: never quite straight, thinner towards b, pale where it was broken off."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    t = np.linspace(0.0, 1.0, joints + 1)
    path = a + (b - a) * t[:, None]
    path[1:-1] += g.uniform(-bend, bend, (joints - 1, 3))
    mesh = pieces.sweep(path, radius * np.linspace(1.12, 0.82, joints + 1), sides=sides)
    axis = (b - a) / np.linalg.norm(b - a)
    shade = g.uniform(0.82, 1.16)
    return mesh.painted(lambda c, n: (1.75 * shade, 1.55 * shade, 1.25 * shade) if abs(float(np.dot(n, axis))) > 0.9
                        else (shade, shade, shade))


def broad_leaf(at, way, up, length: float, width: float, droop: float = 0.12) -> Mesh:
    """A broad leaf from at towards way, its face towards up: pointed, folded on its midrib, its tip
    bending down by droop of its length."""
    at, way, up = (np.asarray(x, dtype=float) for x in (at, way, up))
    way = way / np.linalg.norm(way)
    side = np.cross(way, up)
    side = side / np.linalg.norm(side)
    up = np.cross(side, way)

    def p(u, s, lift):
        return at + way * (length * u) + side * (width * s) + up * (width * lift - length * droop * u * u)

    pts = [p(0, 0, 0), p(0.32, 0, 0), p(0.68, 0, 0), p(1.0, 0, 0),
           p(0.28, 0.5, 0.16), p(0.66, 0.4, 0.13), p(0.28, -0.5, 0.16), p(0.66, -0.4, 0.13)]
    faces = [(0, 4, 1), (1, 4, 5), (1, 5, 2), (2, 5, 3), (0, 1, 6), (1, 7, 6), (1, 2, 7), (2, 3, 7)]
    return Mesh(np.array(pts), faces, closed=False)


def leaf_mix(m: Model, g, leaves: list) -> None:
    """Adds leaves to m in three greens, each a little lighter or darker than the others."""
    by = {FEUILLE_VERTE: [], FEUILLE_SOMBRE: [], FEUILLE_JAUNE: []}
    for mesh in leaves:
        k = g.uniform()
        material = FEUILLE_VERTE if k < 0.55 else FEUILLE_SOMBRE if k < 0.86 else FEUILLE_JAUNE
        by[material].append(mesh.shaded(g, 0.14))
    for material, meshes in by.items():
        if meshes:
            m.add(merge(*meshes), material)


# ---------------------------------------------------------------------- the shelter
SHELTER_W, SHELTER_H, SHELTER_FRONT, SHELTER_BACK, SHELTER_LOW = 2.8, 1.9, 1.0, -1.1, 0.52
DUG = 0.16          # how far the posts go into the sand


def shelter_posts(m: Model, g) -> None:
    """The first stage: two forked posts in front, two short ones behind, the poles they carry."""
    wood = []
    for x in (-SHELTER_W / 2, SHELTER_W / 2):
        for z, top in ((SHELTER_FRONT, SHELTER_H), (SHELTER_BACK, SHELTER_LOW)):
            wood.append(stick(g, (x, -DUG, z), (x + g.uniform(-0.03, 0.03), top, z), 0.062, sides=6))
            for way in (-1, 1):                                             # the fork that holds the pole
                wood.append(stick(g, (x, top - 0.14, z), (x + way * 0.1, top + 0.13, z), 0.028, 0.008, joints=2))
    wood.append(stick(g, (-SHELTER_W / 2 - 0.28, SHELTER_H + 0.03, SHELTER_FRONT),
                      (SHELTER_W / 2 + 0.28, SHELTER_H + 0.05, SHELTER_FRONT), 0.052, 0.03, sides=6, joints=6))
    wood.append(stick(g, (SHELTER_W / 2 + 0.22, SHELTER_LOW + 0.03, SHELTER_BACK),
                      (-SHELTER_W / 2 - 0.22, SHELTER_LOW + 0.04, SHELTER_BACK), 0.045, 0.025, sides=6, joints=6))
    m.add(merge(*wood), POTEAU)


def roof_height(z: float) -> float:
    """The top of the rafters above z."""
    return SHELTER_LOW + (SHELTER_H - SHELTER_LOW) * (z - SHELTER_BACK) / (SHELTER_FRONT - SHELTER_BACK)


def shelter_walls(m: Model, g) -> None:
    """The second stage: the rafters, and sticks standing close against the wind behind and on both
    sides. The front stays open."""
    standing, lying = [], []
    for x in np.linspace(-SHELTER_W / 2 + 0.04, SHELTER_W / 2 - 0.04, 5):
        lying.append(stick(g, (x + g.uniform(-0.06, 0.06), SHELTER_H + 0.1, SHELTER_FRONT + 0.1),
                           (x + g.uniform(-0.06, 0.06), SHELTER_LOW + 0.02, SHELTER_BACK - 0.14), 0.033, joints=5))
    for z in (-0.35, 0.4):
        lying.append(stick(g, (-SHELTER_W / 2 - 0.12, roof_height(z) + 0.035, z),
                           (SHELTER_W / 2 + 0.12, roof_height(z) + 0.035, z), 0.025, 0.02, joints=6))
    for x in np.arange(-SHELTER_W / 2 + 0.17, SHELTER_W / 2 - 0.08, 0.155):
        standing.append(stick(g, (x, -DUG, SHELTER_BACK + g.uniform(-0.03, 0.03)),
                              (x + g.uniform(-0.05, 0.05), SHELTER_LOW + g.uniform(-0.03, 0.06), SHELTER_BACK), 0.03,
                              0.016, joints=3))
    for side in (-1, 1):
        for z in np.arange(SHELTER_BACK + 0.16, 0.34, 0.165):
            x = side * (SHELTER_W / 2 - 0.02 + g.uniform(-0.025, 0.025))
            standing.append(stick(g, (x, -DUG, z), (x + g.uniform(-0.03, 0.03), roof_height(z) + g.uniform(-0.05, 0.03),
                                                    z + g.uniform(-0.04, 0.04)), 0.029, 0.016, joints=3))
    m.add(merge(*standing), ECORCE)
    m.add(merge(*lying), POTEAU)


def shelter_roof(m: Model, g, rows: int, across: int) -> None:
    """The third stage: broad leaves laid from the low edge up, each row over the one below, and two
    sticks over them against the wind."""
    top = np.array((0.0, SHELTER_H + 0.12, SHELTER_FRONT + 0.12))
    low = np.array((0.0, SHELTER_LOW + 0.06, SHELTER_BACK - 0.2))
    down = (low - top) / np.linalg.norm(low - top)
    up = np.cross(down, (1.0, 0.0, 0.0))
    up = up * np.sign(up[1])
    slope = float(np.linalg.norm(low - top))
    step, wide = slope / rows, (SHELTER_W + 0.42) / across
    leaves = []
    for row in range(rows):                                      # from the low edge (row 0) to the ridge
        along = slope - step * (row + 1.0)
        for k in range(across + row % 2):
            x = -(SHELTER_W + 0.42) / 2 + wide * (k + 0.5 - 0.5 * (row % 2)) + g.uniform(-0.3, 0.3) * wide
            at = top + down * (along + g.uniform(-0.25, 0.25) * step) + up * (0.02 + 0.004 * row + g.uniform(0, 0.02))
            way = down + np.array((g.uniform(-0.32, 0.32), 0.0, 0.0)) + up * g.uniform(0.0, 0.1)
            leaves.append(broad_leaf((x, at[1], at[2]), way, up, step * g.uniform(1.9, 2.4), wide * g.uniform(1.5, 1.95),
                                     droop=g.uniform(0.02, 0.09)))
    for k in range(across + 2):                                   # the last row, folded over the front pole
        x = -(SHELTER_W + 0.3) / 2 + (SHELTER_W + 0.3) * k / (across + 1) + g.uniform(-0.05, 0.05)
        leaves.append(broad_leaf((x, SHELTER_H + 0.16 + g.uniform(0, 0.02), SHELTER_FRONT - 0.04),
                                 (g.uniform(-0.35, 0.35), -0.55, 1.0), (0.0, 1.0, 0.55), g.uniform(0.3, 0.44),
                                 wide * g.uniform(1.3, 1.6), droop=0.25))
    leaf_mix(m, g, leaves)
    holds = []
    for f in (0.3, 0.72):
        at = top + down * (slope * f) + up * 0.11
        holds.append(stick(g, (-SHELTER_W / 2 - 0.2, at[1], at[2]), (SHELTER_W / 2 + 0.2, at[1], at[2] + 0.04), 0.028,
                           0.02, joints=6))
    m.add(merge(*holds), POTEAU)


@kit.model("abri_batons_a", ground=DUG + 0.02, seed=7101, tags=TAGS + ("camp", "batiment", "chantier"))
def abri_batons_a(v):
    """The shelter's first stage: four forked posts and the two poles they carry."""
    m = Model("abri_batons_a")
    shelter_posts(m, v.gen)
    return m


@kit.model("abri_batons_b", lods=2, ground=DUG + 0.02, seed=7101, tags=TAGS + ("camp", "batiment", "chantier"))
def abri_batons_b(v):
    """The shelter's second stage: the frame with its rafters and its standing sticks, no roof yet."""
    m = Model("abri_batons_b")
    shelter_posts(m, v.gen)
    shelter_walls(m, v.gen)
    return m


@kit.model("abri_batons", lods=2, ground=DUG + 0.02, seed=7101, tags=TAGS + ("camp", "batiment", "chantier"))
def abri_batons(v):
    """The first shelter, finished: standing sticks and a roof of broad leaves, open to the front
    (+z), 2.8 m between its front posts and 1.9 m high there. Stages: abri_batons_a, abri_batons_b."""
    m = Model("abri_batons")
    shelter_posts(m, v.gen)
    shelter_walls(m, v.gen)
    shelter_roof(m, v.gen, v.detail(10, 6), v.detail(11, 7))
    return m


# ---------------------------------------------------------------------- the rain collector
# The pale flesh of a coconut, painted darker where the husk side shows.
CHAIR_COCO = M("chair_coco", 0xE9DEC6, 0.75)
ROOF_R, ROOF_H, MOUTH_Y = 0.95, 1.75, 1.04


def coconut_bowl(g, m: Model) -> None:
    """Half a great coconut shell, its rim at 0.9 m: brown outside, pale inside."""
    husk = np.array(NOIX.base()[:3]) / np.array(CHAIR_COCO.base()[:3])
    shell = pieces.lathe([(0.0, 0.52), (0.2, 0.55), (0.32, 0.65), (0.38, 0.78), (0.38, 0.9),
                          (0.33, 0.9), (0.31, 0.79), (0.24, 0.68), (0.13, 0.62), (0.0, 0.6)], 12)
    fibres = [g.uniform(0.8, 1.2) for _ in range(12)]
    def paint(c, n):
        out = float(n[0] * c[0] + n[2] * c[2]) > 0.02 or (n[1] < -0.3 and c[1] < 0.66)
        if not out:
            return (1.0, 1.0, 1.0)
        k = fibres[int((math.atan2(c[2], c[0]) + math.pi) / TAU * 12) % 12]
        return tuple(husk * k)
    m.add(shell.painted(paint), CHAIR_COCO)


@kit.model("recuperateur_pluie", lods=2, ground=0.1, tags=TAGS + ("camp", "batiment"))
def recuperateur_pluie(v):
    """A rain catcher: broad leaves laid in a funnel on a frame of sticks, over half a coconut shell
    that holds the fresh water (node 'eau': hide it when the shell is empty)."""
    g = v.gen
    m = Model("recuperateur_pluie")
    corners = [np.array((x * ROOF_R, ROOF_H + g.uniform(-0.04, 0.06), z * ROOF_R))
               for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    wood, cords, lines = [], [], []
    for c, d in zip(corners, corners[1:] + corners[:1]):
        foot = np.array((c[0] * 1.08, -0.06, c[2] * 1.08))
        wood.append(stick(g, foot, c + (0, 0.14, 0), 0.052, sides=v.sides(6)))
        over = (d - c) * 0.09
        wood.append(stick(g, c - over, d + over, 0.036, 0.018, sides=v.sides(5)))
        cords += [pieces.torus(0.055, 0.011, 8, 4).moved(c[0], c[1] + dy, c[2]) for dy in (-0.022, 0.022)]
        away = np.array((c[0] * 1.55, 0.05, c[2] * 1.55))
        lines.append(pieces.rope(c + (0, 0.04, 0), away, 0.012, sag=0.04, segments=4, sides=3))
        wood.append(stick(g, away + (0, -0.07, 0), away + (-c[0] * 0.03, 0.14, -c[2] * 0.03), 0.034, 0.0, joints=2))
    # The coconut shell sits in three crossed sticks, bound under it.
    for k in range(3):
        a = k * TAU / 3 + 0.5
        out = np.array((math.cos(a), 0.0, math.sin(a)))
        wood.append(stick(g, out * 0.5 + (0, -0.05, 0), out * 0.14 + (0, 0.54, 0), 0.042, 0.012, sides=v.sides(6)))
        wood.append(stick(g, out * 0.42 + (0, 0.1, 0), out * 0.42 + (0, 0.82, 0), 0.028, 0.012))
    cords.append(pieces.torus(0.19, 0.016, 12, 4).moved(0, 0.54, 0))
    cords.append(pieces.torus(0.415, 0.012, 16, 4).moved(0, 0.76, 0))
    m.add(merge(*wood).shaded(g, 0.14), BOIS_FLOTTE)
    m.add(merge(*cords, *lines).shaded(g, 0.12), CORDE)
    coconut_bowl(g, m)

    mouth = np.array((0.0, MOUTH_Y, 0.0))

    def funnel(s, u):
        """The funnel at s around (0 to 4, one side each) and u down it (0 the sticks, 1 the mouth)."""
        k = int(s) % 4
        rim = corners[k] + (corners[(k + 1) % 4] - corners[k]) * (s % 1.0)
        a = math.atan2(rim[2], rim[0])
        low = mouth + (0.1 * math.cos(a), 0.0, 0.1 * math.sin(a))
        return rim + (low - rim) * u - (0, 0.17 * math.sin(math.pi * u), 0)

    leaves = []
    # Three rows, each laid over the one below: the rain runs from leaf to leaf down to the mouth.
    for row, (u0, u1, count, width) in enumerate(((0.55, 1.0, 9, 0.36), (0.27, 0.78, v.detail(14, 12), 0.45),
                                                  (-0.04, 0.5, v.detail(20, 16), 0.46))):
        for i in range(count):
            s = (i + 0.5 * (row % 2) + g.uniform(-0.12, 0.12)) * 4 / count % 4
            a, b = funnel(s, u0), funnel(s, u1)
            a = a + (0, 0.014 * row + g.uniform(0, 0.012), 0)
            b = b + (0, 0.014 * row, 0)
            leaves.append(broad_leaf(a, b - a, (0, 1, 0), float(np.linalg.norm(b - a)) * g.uniform(1.0, 1.12),
                                     width * g.uniform(0.9, 1.12), droop=0.0))
    # A curled leaf at the mouth, that pours into the shell.
    for k in range(4):
        a = k * TAU / 4 + 0.4
        out = np.array((math.cos(a), 0.0, math.sin(a)))
        leaves.append(broad_leaf(mouth + out * 0.1 + (0, 0.04, 0), -out * 0.05 + np.array((0, -0.18, 0)), out,
                                 0.19, 0.13, droop=0.0))
    leaf_mix(m, g, leaves)
    m.add(pieces.torus(0.11, 0.016, 10, 4).moved(0, MOUTH_Y + 0.01, 0).shaded(g, 0.12), CORDE)
    m.child("eau").add(pieces.cylinder(0.315, 0.012, 14).moved(0, 0.855, 0), EAU_DOUCE)   # hidden when empty
    m.socket("eau", T.translate(0, 0.9, 0))
    return m
