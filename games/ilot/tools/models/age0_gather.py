"""Age 0: what one picks up and carries (a stick, a coil of rope), and the heaps that grow on a site as
things are brought to it, in three sizes (tas_pierres and tas_planches are in age0_house.py).

Front of every model: +z. What is held in the hand lies along x, so that it is seen lengthwise."""

from __future__ import annotations

import math

import numpy as np

from age0 import ECORCE_CLAIRE, FISH, PROFILES
from age0_camp import COOKED, NAGEOIRE_GRILLEE, OEIL_CUIT, POISSON_GRILLE, POISSON_SECHE
from age0_things import CHAIR_COCO, FEUILLE_SOMBRE, FEUILLE_VERTE, broad_leaf, leaf_mix, stick
from age0_tools import AUBIER, log_along_x, sawn_face
from common import (BOIS_FLOTTE, CORDE, NOIX, PLANCHE_CLAIRE, POTEAU, TAU, M, Material, Mesh, Model, T, fish, kit, lin, merge,
                    pieces)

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


# ---------------------------------------------------------------------- what is held: small, its
# length along x, its origin at the middle of its base, so that it sits in the hollow of the hand
@kit.model("planche", ground=0.005, seed=7311, tags=TAGS + ("ressource",))
def planche(v):
    """A short sawn board to hold in the hand or to lie on the ground, 0.38 m along x: pale new wood,
    the marks of the saw across it, no nail."""
    g = v.gen
    board = pieces.box(0.38, 0.026, 0.11, bevel=0.005)
    cuts = [pieces.box(0.006, 0.0014, 0.096).at(T.translate(x, 0.0255, 0), T.rotate_y(g.uniform(-0.12, 0.12)))
            for x in np.linspace(-0.155, 0.155, 7)]
    m = Model("planche")
    m.add(board.painted(lambda c, n: (0.82, 0.74, 0.62) if abs(n[0]) > 0.9 else (1.0, 1.0, 1.0)).shaded(g, 0.06),
          AUBIER, T.rotate_y(-0.35))
    m.add(merge(*cuts).painted((0.72, 0.66, 0.58)), AUBIER, T.rotate_y(-0.35))
    for end in (-1, 1):                                       # the rings of the cut ends
        ring = pieces.torus(0.008, 0.0016, 9, 3).at(T.translate(end * 0.191, 0.013, 0.015), T.rotate_z(math.pi / 2))
        m.add(ring.painted((0.55, 0.46, 0.34)), AUBIER, T.rotate_y(-0.35))
    m.socket("grip", T.translate(0, 0.013, 0))
    return m.rest()


@kit.model("feuilles", ground=0.02, seed=7312, tags=TAGS + ("ressource",))
def feuilles(v):
    """A few broad leaves held by their stalks, 0.3 m along x."""
    g = v.gen
    m = Model("feuilles")
    leaves = []
    for k, (turn, high, length) in enumerate(((0.5, 0.012, 0.23), (-0.45, 0.02, 0.24), (0.02, 0.034, 0.28), (0.17, 0.006, 0.2))):
        way = (math.cos(turn), 0.06 * k, math.sin(turn))
        leaves.append(broad_leaf((-0.13, high, 0.0), way, (-0.1, 1.0, 0.15 * turn), length, length * 0.52, droop=0.07))
    leaf_mix(m, g, leaves)
    stalks = [pieces.sweep([(-0.185, 0.02 + 0.006 * k, z), (-0.125, 0.018 + 0.005 * k, z * 0.4)], 0.0045, sides=5)
              for k, z in enumerate((-0.012, 0.0, 0.013))]
    m.add(merge(*stalks), FEUILLE_SOMBRE)
    tie = pieces.torus(0.016, 0.005, 9, 4).at(T.translate(-0.14, 0.024, 0.0), T.rotate_z(math.pi / 2))
    m.add(tie, CORDE)
    m.socket("grip", T.translate(-0.13, 0.022, 0.0))
    return m.rest()


# ---------------------------------------------------------------------- the opened coconut
CHAIR_BLANCHE = M("chair_blanche", 0xF5F0E2, 0.7)


def half_coconut(g, m: Model, *at) -> None:
    """Half a coconut standing on its round side, cup up: brown husk, a dark shell, white flesh."""
    husk = np.array(NOIX.base()[:3]) / np.array(CHAIR_BLANCHE.base()[:3])
    half = pieces.lathe([(0.0, 0.0), (0.052, 0.006), (0.084, 0.036), (0.096, 0.088), (0.074, 0.09), (0.062, 0.054),
                         (0.038, 0.032), (0.0, 0.026)], 12)
    fibres = [g.uniform(0.75, 1.3) for _ in range(12)]

    def paint(c, n):
        outwards = float(n[0] * c[0] + n[2] * c[2]) > 0.001 and math.hypot(c[0], c[2]) > 0.045 or n[1] < -0.3 and c[1] < 0.02
        if not outwards:
            return (1.0, 1.0, 1.0)
        return tuple(husk * fibres[int((math.atan2(c[2], c[0]) + math.pi) / TAU * 12) % 12])

    m.add(half.painted(paint), CHAIR_BLANCHE, *at)
    shell = pieces.torus(0.091, 0.0048, 12, 4).moved(0, 0.089, 0)
    m.add(shell.painted((0.45, 0.4, 0.35)), NOIX, *at)


@kit.model("coco_ouverte", ground=0.02, seed=7313, tags=TAGS + ("ressource",))
def coco_ouverte(v):
    """A coconut split in two, both halves showing their white flesh, 0.38 m across: on the ground, or
    in the hand at half its size (as the whole nut is held)."""
    g = v.gen
    m = Model("coco_ouverte")
    half_coconut(g, m, T.compose(T.translate(-0.093, 0.004, 0.02), T.rotate_x(0.22), T.rotate_z(0.12)))
    half_coconut(g, m, T.compose(T.translate(0.092, 0.026, -0.018), T.rotate_x(0.5), T.rotate_z(-0.24)))
    m.socket("grip", T.translate(0, 0.05, 0))
    return m.rest(centre=True)


@kit.model("coco_moitie", ground=0.02, seed=7313, tags=TAGS + ("ressource",))
def coco_moitie(v):
    """Half of an opened coconut, to be held at half its size, cup up, between the thumb and the fingers of an open hand,
    where the two of coco_ouverte do not fit: on its origin it leaves room for the thumb of a left hand, on its grip for
    that of a right one."""
    m = Model("coco_moitie")
    aside = 0.034
    half_coconut(v.gen, m, T.translate(aside, 0, 0))
    m.socket("grip", T.rotate_y(math.pi))
    return m


# ---------------------------------------------------------------------- what is cooked and dried
def upper(mesh: Mesh) -> Mesh:
    """The faces of mesh above y = 0, with their vertices only."""
    faces = [f for f in mesh.faces if mesh.vertices[list(f)][:, 1].mean() > 0.0]
    used = sorted({i for f in faces for i in f})
    index = {old: new for new, old in enumerate(used)}
    return Mesh(mesh.vertices[used], [tuple(index[i] for i in f) for f in faces], closed=mesh.closed)


def lying_fish(v, name: str, cooked: str | None) -> Model:
    """A dorade lying on its side, head towards +x, to be held across the hand or laid on the fire."""
    g = v.gen
    length, height, width, profile, back, belly, extra = FISH["dorade"]
    looks, shade = dict(extra), 0.0
    if cooked:
        back, belly, looks["stripes"], shade = COOKED[cooked]
    catch = fish(g, length * 0.78, height * 0.78, width * 0.78, PROFILES[profile], (lin(back), lin(belly)), **looks)
    turn = T.compose(T.rotate_y(math.pi / 2), T.rotate_z(math.pi / 2))
    parts = []
    for mesh, mat in catch.root.parts:
        if cooked:
            mat = {"ecaille": POISSON_GRILLE, "nageoire": NAGEOIRE_GRILLEE, "oeil": OEIL_CUIT}.get(mat.name, mat)
            if mat is not OEIL_CUIT:
                mesh = mesh.shaded(g, shade)
        mesh = mesh.transformed(turn)
        parts.append((upper(mesh) if mat.name.startswith("oeil") else mesh, mat))
    m = Model(name)
    for mesh, mat in parts:
        m.add(mesh, mat)
    m.socket("grip", T.translate(0, 0.03, 0))
    return m.rest(centre=True)


@kit.model("poisson_cru", ground=0.005, seed=7314, tags=TAGS + ("poisson",))
def poisson_cru(v):
    """A raw dorade on its side, 0.4 m along x: in the hand, or just laid on the fire."""
    return lying_fish(v, "poisson_cru", None)


@kit.model("poisson_grille", ground=0.005, seed=7314, tags=TAGS + ("poisson",))
def poisson_grille(v):
    """The same, golden with the marks of the fire: ready to eat."""
    return lying_fish(v, "poisson_grille", "doree")


COQUILLE_CUITE = M("coquille_cuite", 0xE7AF8C, 0.5, double_sided=True)
NOIX_SAINT_JACQUES = M("noix_saint_jacques", 0xF4E6C8, 0.6)
CORAIL = M("corail", 0xE8702E, 0.55)


def fan(depth: float, radius: float = 0.09) -> Mesh:
    """Half a scallop shell, its hinge at the origin and its ribs towards +z, cupped downwards."""
    n = 24
    points, faces = [(0.0, 0.0, 0.0)], []
    for k in range(n + 1):
        a = math.pi * (0.1 + 0.8 * k / n)
        r = radius * (1.0 if k % 2 == 0 else 0.96)
        rib = 0.0045 if k % 2 == 0 else 0.0
        points.append((math.cos(a) * r * 0.55, -depth * 0.8 * math.sin(a) + rib * 0.5, math.sin(a) * r * 0.55))
        points.append((math.cos(a) * r, -depth * 0.2 * math.sin(a) + rib, math.sin(a) * r))
    for k in range(n):
        near, far = 1 + 2 * k, 2 + 2 * k
        faces += [(0, near + 2, near), (near, near + 2, far + 2), (near, far + 2, far)]
    return Mesh(np.array(points), faces, closed=False)


def ribbed(mesh: Mesh) -> Mesh:
    return mesh.painted(lambda c, n: (1.0, 0.82, 0.74) if int((math.atan2(c[2], c[0]) / math.pi) * 14) % 2 else (1.0, 1.0, 1.0))


@kit.model("coquillage_cuit", ground=0.005, seed=7315, tags=TAGS + ("ressource",))
def coquillage_cuit(v):
    """A scallop opened by the fire, its lid thrown back, the browned meat and its orange coral in the
    shell: in the hand, or on the fire where the raw shell ('coquillage_b') was laid."""
    g = v.gen
    m = Model("coquillage_cuit")
    hinge = (0.0, 0.026, -0.045)
    m.add(ribbed(fan(0.026)), COQUILLE_CUITE, T.translate(*hinge))
    m.add(ribbed(fan(0.02).displaced(lambda p: p * (1, -1, 1)).flipped()), COQUILLE_CUITE,
          T.compose(T.translate(hinge[0], hinge[1] + 0.002, hinge[2]), T.rotate_x(-1.95)))
    meat = pieces.lathe([(0.0, 0.0), (0.028, 0.002), (0.033, 0.014), (0.026, 0.024), (0.0, 0.027)], 9)
    meat = meat.painted(lambda c, n: (0.78, 0.45, 0.2) if n[1] > 0.55 else (1.0, 1.0, 1.0))
    m.add(meat.shaded(g, 0.08), NOIX_SAINT_JACQUES, T.translate(-0.006, 0.006, 0.006))
    coral = pieces.sweep([(0.03, 0.014, -0.02), (0.04, 0.018, 0.004), (0.034, 0.016, 0.028), (0.018, 0.013, 0.04)],
                         (0.005, 0.012, 0.01, 0.003), sides=6)
    m.add(coral, CORAIL)
    ears = pieces.box(0.05, 0.008, 0.014, bevel=0.002).moved(0, hinge[1] - 0.008, hinge[2])
    m.add(ears, COQUILLE_CUITE)
    m.socket("grip", T.translate(0, 0.015, 0))
    return m.rest(centre=True)


def dried_fish(g, m: Model, *at, scored: bool = True) -> None:
    """A fish split open and dried, lying flat, its head towards +x: 0.3 m. scored: the cuts of its flesh
    and its eye, left out where many are heaped."""
    def flat(outline, thick=0.014):
        return pieces.hull([(x, y, z) for x, z in outline for y in (0.0, thick * (1.0 if abs(z) < 0.03 else 0.5))])

    body = flat(((0.15, 0.0), (0.115, 0.038), (0.05, 0.068), (-0.03, 0.058), (-0.1, 0.014),
                 (-0.1, -0.014), (-0.03, -0.058), (0.05, -0.068), (0.115, -0.038)))
    body = body.painted(lambda c, n: (0.72, 0.62, 0.5) if abs(c[2]) > 0.046 else (1.0, 1.0, 1.0))
    tail = merge(*[flat(((-0.095, 0.0), (-0.165, side * 0.052), (-0.14, side * 0.006), (-0.095, side * 0.013)), 0.008)
                   for side in (-1, 1)])
    m.add(body.shaded(g, 0.14), POISSON_SECHE, *at)
    m.add(tail.painted((0.62, 0.5, 0.38)).shaded(g, 0.1), POISSON_SECHE, *at)
    if not scored:
        m.add(pieces.beam((-0.1, 0.0145, 0.0), (0.12, 0.0145, 0.0), 0.009, sides=4).painted((0.66, 0.46, 0.3)), POISSON_SECHE, *at)
        return
    spine = pieces.beam((-0.1, 0.0136, 0.0), (0.12, 0.0136, 0.0), 0.0055, sides=4)
    cuts = [pieces.beam((x, 0.0132, side * 0.008), (x - 0.022, 0.0118, side * 0.048), 0.0036, sides=4)
            for x in (0.085, 0.045, 0.005, -0.035) for side in (-1, 1)]
    m.add(merge(spine, *cuts).painted((0.66, 0.46, 0.3)), POISSON_SECHE, *at)
    eye = pieces.cylinder(0.008, 0.004, 7).moved(0.115, 0.012, 0.016)
    m.add(eye.painted((0.22, 0.18, 0.15)), POISSON_SECHE, *at)


@kit.model("poisson_seche", ground=0.005, seed=7316, tags=TAGS + ("ressource",))
def poisson_seche(v):
    """A dried fish, split and flat, 0.32 m along x: in the hand, on the ground or in the stores."""
    m = Model("poisson_seche")
    dried_fish(v.gen, m, T.rotate_y(0.0))
    m.socket("grip", T.translate(0, 0.008, 0))
    return m.rest(centre=True)


# ---------------------------------------------------------------------- the stores, without baskets
@kit.model("tas_noix", variants=3, ground=0.02, seed=7317, tags=TAGS + ("ressource",))
def tas_noix(v):
    """Coconuts brought together on the ground, in three sizes: a (three), b (seven), c (fourteen)."""
    g = v.gen
    m = Model("tas_noix")
    R = 0.095
    layers = (((0, 0), (1, 0), (0.5, 0.85)),
              ((0, 0), (1, 0), (2, 0), (0.5, 0.87), (1.5, 0.87)),
              ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (0, 2), (1, 2), (2, 2)))[v.index]
    stacked = (((), ()), (((0.75, 0.45), (1.45, 0.4)), ()), (((0.5, 0.5), (1.5, 0.5), (0.5, 1.5), (1.5, 1.5)), ((1.0, 1.0),)))[v.index]
    middle = np.array((np.mean([x for x, _ in layers]), np.mean([z for _, z in layers])))
    nuts = []
    for level, spots in enumerate((layers, *stacked)):
        for x, z in spots:
            at = (np.array((x, z)) - middle) * R * 1.9
            ball = pieces.icosphere(1.0, 1).at(T.scale(R, R * 1.12, R))
            stripes = g.uniform(0.72, 1.3, 9)
            ball = ball.painted(lambda c, n, s=stripes: (s[int((math.atan2(c[2], c[0]) + math.pi) / TAU * 8.99)],) * 3)
            tip = pieces.cone(R * 0.2, R * 0.3, 5).moved(0, R * 0.98, 0).painted((0.55, 0.5, 0.4))
            nuts.append(merge(ball, tip).at(T.translate(at[0], R * 1.05 + level * R * 1.55, at[1]),
                                            T.rotate_x(g.uniform(-0.9, 0.9)), T.rotate_z(g.uniform(-0.9, 0.9))).shaded(g, 0.08))
    m.add(merge(*nuts), NOIX)
    return m.rest()


@kit.model("tas_poissons_seches", variants=3, ground=0.02, seed=7318, tags=TAGS + ("ressource",))
def tas_poissons_seches(v):
    """Dried fish laid on broad leaves, in three sizes: a (two), b (five), c (nine)."""
    g = v.gen
    m = Model("tas_poissons_seches")
    R = (0.22, 0.3, 0.36)[v.index]
    leaves = [broad_leaf((0.0, 0.004, 0.0), (math.cos(a), 0.0, math.sin(a)), (0, 1, 0), R * 1.2, R * 0.75, droop=0.0)
              for a in np.arange(5) * TAU / 5 + 0.4]
    leaf_mix(m, g, leaves)
    count = (2, 5, 9)[v.index]
    for k in range(count):
        level = k // 3
        across = (k % 3 - 1) * 0.11 if count > 2 else (k - 0.5) * 0.12
        turn = g.uniform(-0.25, 0.25) + (math.pi if k % 2 else 0.0) + (level % 2) * 1.35
        x, z = g.uniform(-0.03, 0.03), across
        if level % 2:
            x, z = across * 0.9, g.uniform(-0.03, 0.03)
        dried_fish(g, m, T.compose(T.translate(x, 0.012 + level * 0.016, z), T.rotate_y(turn)), scored=level == (count - 1) // 3)
    return m.rest()


# ---------------------------------------------------------------------- the back pack
TRESSE = M("tresse", 0xB99A66, 0.95, double_sided=True)


@kit.model("sac_corde", ground=0.01, seed=7319, tags=TAGS + ("camp",))
def sac_corde(v):
    """A back pack woven from rope, 0.46 m high: a basket weave, a flap closed by a stick, two straps
    at its back (-z)."""
    g = v.gen
    m = Model("sac_corde")
    sectors, rows = 20, 10
    heights = np.linspace(0.0, 0.4, rows + 1)
    wide = np.interp(heights, (0.0, 0.03, 0.1, 0.22, 0.32, 0.4), (0.1, 0.148, 0.172, 0.168, 0.15, 0.125))
    deep = np.interp(heights, (0.0, 0.03, 0.1, 0.22, 0.32, 0.4), (0.055, 0.09, 0.112, 0.105, 0.088, 0.07))
    rings = []
    for j, (y, a, b) in enumerate(zip(heights, wide, deep)):
        angle = np.arange(sectors) * TAU / sectors
        c, s = np.cos(angle), np.sin(angle)
        bulge = 1.0 + np.where((np.arange(sectors) + j) % 2 == 0, 0.035, -0.02) * (0.0 if j in (0, rows) else 1.0)
        rings.append(np.stack((a * np.sign(c) * np.abs(c) ** 0.7 * bulge, np.full(sectors, y),
                               -b * np.sign(s) * np.abs(s) ** 0.7 * bulge), axis=1))
    body = pieces.loft(rings, True, False)

    def weave(c, n):
        i = int((math.atan2(-c[2], c[0]) % TAU) / TAU * sectors)
        j = int(c[1] / 0.04)
        k = 1.12 if (i // 1 + j) % 2 == 0 else 0.72
        return (k, k * 0.97, k * 0.9)

    m.add(body.painted(weave).shaded(g, 0.07), TRESSE)

    def around(y, a, b, radius):
        angle = np.arange(28) * TAU / 28
        c, s = np.cos(angle), np.sin(angle)
        path = np.stack((a * np.sign(c) * np.abs(c) ** 0.7, np.full(28, y), -b * np.sign(s) * np.abs(s) ** 0.7), axis=1)
        return pieces.sweep(path, radius, sides=5, closed_path=True)

    rim = merge(around(0.4, 0.127, 0.072, 0.012), around(0.035, 0.153, 0.094, 0.008))
    m.add(rim.painted(lambda c, n: (1.0, 1.0, 1.0) if math.sin(math.atan2(c[2], c[0]) * 26 + c[1] * 200) > 0 else
                      (0.75, 0.72, 0.66)), CORDE)
    # the flap: from the back over the mouth and down the front
    spine = pieces.curve([(0.0, 0.385, -0.076), (0.0, 0.452, -0.03), (0.0, 0.456, 0.04), (0.0, 0.4, 0.098), (0.0, 0.3, 0.128),
                          (0.0, 0.25, 0.13)], 2)
    cols = 8
    pts = [(x * (1.0 if k < len(spine) - 2 else 0.86), y - abs(x) * x * 0.6, z - x * x * 1.7)
           for k, (_, y, z) in enumerate(spine) for x in np.linspace(-0.122, 0.122, cols + 1)]
    faces = []
    for k in range(len(spine) - 1):
        for i in range(cols):
            a, b = k * (cols + 1) + i, k * (cols + 1) + i + 1
            faces += [(a, a + cols + 1, b + cols + 1), (a, b + cols + 1, b)]
    flap = Mesh(np.array(pts), faces, closed=False)
    squares = np.array([1.14 if (f // 2 // cols + f // 2 % cols) % 2 == 0 else 0.76 for f in range(len(faces))])
    flap.colors = np.clip(flap.face_colors() * squares[:, None], 0, 1)
    m.add(flap.shaded(g, 0.06), TRESSE)
    border = [pts[k * (cols + 1)] for k in range(len(spine))] + pts[-(cols + 1) + 1:] + \
        [pts[k * (cols + 1) + cols] for k in reversed(range(len(spine) - 1))]
    m.add(pieces.sweep(border, 0.0085, sides=5), CORDE)
    toggle = pieces.sweep([(-0.04, 0.262, 0.14), (0.04, 0.268, 0.14)], 0.011, sides=6)
    loop = pieces.torus(0.018, 0.0055, 9, 4).at(T.translate(0, 0.24, 0.13), T.rotate_x(math.pi / 2))
    m.add(toggle.shaded(g, 0.1), POTEAU)
    m.add(loop, CORDE)
    straps = [pieces.sweep(pieces.curve([(side * 0.06, 0.39, -0.074), (side * 0.095, 0.37, -0.155), (side * 0.11, 0.22, -0.19),
                                         (side * 0.105, 0.08, -0.165), (side * 0.11, 0.045, -0.09)], 4), 0.017, sides=6,
                           scale_xy=(0.55, 1.5)) for side in (-1, 1)]
    m.add(merge(*straps).painted(lambda c, n: (1.0, 1.0, 1.0) if int(c[1] / 0.022) % 2 == 0 else (0.76, 0.72, 0.64)), CORDE)
    m.socket("grip", T.translate(0, 0.456, 0.0))
    return m.rest()
