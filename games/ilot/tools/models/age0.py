"""Age 0, the wreck: the beach, its plants and stones, the wreck, the first camp, the hut in three
building stages, the rowboat, the first tools (held in first person) and the fish of the shore.

Front of every model: +z (glTF's convention); boats and fish have their bow or head at +z."""

from __future__ import annotations

import math

import numpy as np

from common import (ALGUE, BOIS_FLOTTE, BRAISE, BUCHE, CENDRE, CHARBON, CHAUME, CHAUME_PALME, CHAUME_TOIT, COQUILLE,
                    COQUILLE_ROSE, CORDE, ECORCE, FER, FEUILLAGE, FEUILLAGE_SOMBRE, FLAMME, FLAMME_COEUR, FOUGERE,
                    GALET, HERBE, M, MEMBRURE, NACRE, NOIX, NOIX_VERTE, PALME, PALME_SECHE, PIERRE, PIERRE_SOMBRE,
                    PLANCHE, PLANCHE_CLAIRE, PLANCHE_SOMBRE, POTEAU, ROUILLE, SABLE, STIPE, TAU, VOILE_SALE,
                    Material, Mesh, Model, T, fish, kit, lin, merge, noise, palm_crown, palm_trunk, pieces,
                    plank_wall, thatch_roof)
from modelkit import noise, weld

TAGS = ("age0",)


# ---------------------------------------------------------------------- plants
@kit.model("palmier", variants=4, lods=3, tags=TAGS + ("plante",))
def palmier(v):
    """A coconut palm: a curved ringed trunk, a crown of drooping fronds, coconuts under it."""
    g = v.gen
    h = g.uniform(6.5, 10.5)
    trunk, top, _ = palm_trunk(g, h, lean=g.uniform(0.8, 3.2), radius=0.2, sides=v.sides(8), segments=v.detail(16, 10, 6),
                               turn=g.uniform(0, TAU))
    green, dry = palm_crown(g, top, count=v.detail(11, 8, 6), length=g.uniform(4.4, 5.4), segments=v.detail(10, 6, 4),
                               dead=int(g.integers(1, 3)))
    m = Model("palmier").add(trunk, STIPE).add(green, PALME).add(dry, PALME_SECHE)
    m.add(pieces.cone(0.26, 0.6, v.sides(7)).shaded(g, 0.1), STIPE, T.translate(*(top - (0, 0.45, 0))))
    nuts = []
    for k in range(int(g.integers(3, 6))):
        a = g.uniform(0, TAU)
        nuts.append(pieces.icosphere(0.13, v.detail(1, 0, 0)).at(T.translate(*(top + (0.24 * math.cos(a), -0.32 - g.uniform(0, 0.15), 0.24 * math.sin(a)))),
                                                                     T.scale(1, 1.15, 1)).shaded(g, 0.15))
    m.add(merge(*nuts), NOIX if v.index % 2 == 0 else NOIX_VERTE)
    return m


@kit.model("palmier_jeune", variants=2, lods=2, tags=TAGS + ("plante",))
def palmier_jeune(v):
    """A young palm, two to three metres, its fronds still rising."""
    g = v.gen
    trunk, top, _ = palm_trunk(g, g.uniform(1.4, 2.4), lean=g.uniform(0.2, 0.8), radius=0.13, sides=v.sides(7),
                               segments=v.detail(8, 5), turn=g.uniform(0, TAU))
    green, dry = palm_crown(g, top, count=v.detail(9, 6), length=g.uniform(1.9, 2.5), segments=v.detail(8, 5), dead=0,
                            droop=0.3)
    return Model("palmier_jeune").add(trunk, STIPE).add(green, PALME)


@kit.model("arbre_plage", variants=3, lods=2, tags=TAGS + ("plante",))
def arbre_plage(v):
    """A broad beach tree: a short leaning trunk, spreading branches, flat layered canopies."""
    g = v.gen
    wood, tips = pieces.branches(g, height=g.uniform(1.6, 2.4), radius=0.22, levels=2, children=(2, 3), spread=0.95,
                                 ratio=0.72, sides=v.sides(7), lean=tuple(g.uniform(-0.3, 0.3, 2)))
    m = Model("arbre_plage").add(wood.shaded(g, 0.1), ECORCE)
    crowns = []
    for pos, size in tips:
        for k in range(2):
            r = size * g.uniform(0.75, 1.0) * (1.0 if k == 0 else 0.7)
            crowns.append(pieces.blob(r, g, subdivisions=v.detail(1, 0), lumpiness=0.3, squash=0.5)
                          .moved(*(pos + (g.uniform(-0.3, 0.3), 0.15 + 0.35 * k, g.uniform(-0.3, 0.3)))))
    m.add(merge(*crowns).shaded(g, 0.22), FEUILLAGE if v.index != 1 else FEUILLAGE_SOMBRE)
    return m


FEUILLES = M("feuilles", 0x5C9442, 0.8, double_sided=True, tint=True, through=0.35)


def leaf(at, out, length: float, width: float) -> Mesh:
    """A leaf from at towards out, folded on its spine: four triangles, both sides seen."""
    at, out = np.asarray(at, dtype=float), np.asarray(out, dtype=float)
    out = out / np.linalg.norm(out)
    side = np.cross(out, (0.0, 1.0, 0.0))
    side = side / max(float(np.linalg.norm(side)), 1e-6) if np.linalg.norm(side) > 1e-6 else np.array((1.0, 0.0, 0.0))
    up = np.cross(side, out)
    mid = at + out * length * 0.5
    pts = [at, mid + side * width / 2 + up * width * 0.22, at + out * length, mid - side * width / 2 + up * width * 0.22, mid]
    return Mesh(np.array(pts), [(0, 1, 4), (4, 1, 2), (0, 4, 3), (4, 2, 3)], closed=False)


@kit.model("buisson", variants=3, lods=2, tags=TAGS + ("plante",))
def buisson(v):
    """A low bush: a few dark masses bristling with leaves."""
    g = v.gen
    rooms, masses, cores, leaves = [], [], [], []
    for _ in range(int(g.integers(3, 6))):          # the first shape drawn whole, so that its box is kept
        r = g.uniform(0.35, 0.7)
        a = g.uniform(0, TAU)
        d = g.uniform(0, 0.5)
        c = np.array((d * math.cos(a), r * 0.55, d * math.sin(a)))
        rooms.append(pieces.blob(r, g, subdivisions=v.detail(1, 0), squash=0.7).moved(*c))
        masses.append((r, c))
    for r, c in masses:
        cores.append(pieces.blob(r * 0.72, g, subdivisions=v.detail(1, 0), squash=0.72).moved(*c))
        for _ in range(v.detail(44, 14)):
            n = g.normal(size=3)
            n[1] = abs(n[1]) - 0.15
            n /= np.linalg.norm(n)
            root = c + n * r * np.array((0.72, 0.55, 0.72))
            root[1] = max(root[1], 0.04)
            out = n + g.uniform(-0.45, 0.45, 3) + (0.0, 0.25, 0.0)
            tone = float(g.uniform(0.72, 1.18))
            length = float(g.uniform(0.2, 0.34)) * v.detail(1.0, 1.5)
            leaves.append(leaf(root, out, length, length * 0.52).painted((tone, tone, tone * 0.92)))

    def grounded(mesh):
        return mesh.displaced(lambda p: np.where(p[:, 1:2] < 0, p * (1, 0, 1), p))

    core, foliage = grounded(merge(*cores)), grounded(merge(*leaves))
    lo, hi = grounded(merge(*rooms)).bounds()                    # both fill the box of the first shape
    a, b = merge(core, foliage).bounds()

    def place(p):
        return (p - a) * ((hi - lo) / (b - a)) + lo

    dark = v.index == 2
    m = Model("buisson").add(core.displaced(place).shaded(g, 0.2), FEUILLAGE_SOMBRE)
    return m.add(foliage.displaced(place), FEUILLAGE_SOMBRE if dark else FEUILLES).rest()


@kit.model("fougere", variants=2, lods=2, tags=TAGS + ("plante",))
def fougere(v):
    """A fern: a rosette of arching fronds."""
    g = v.gen
    fronds = []
    n = v.detail(9, 6)
    for k in range(n):
        f = pieces.frond(g.uniform(0.7, 1.1), 0.22, droop=0.55, segments=v.detail(7, 4), gen=g, rise=0.45, fold=0.2,
                         rachis=0.008)
        fronds.append(f.at(T.rotate_y(k * TAU / n + g.uniform(-0.2, 0.2)), T.rotate_z(g.uniform(0.3, 0.7))).shaded(g, 0.15))
    return Model("fougere").add(merge(*fronds), FOUGERE)


@kit.model("herbe_dune", variants=3, lods=2, tags=TAGS + ("plante",))
def herbe_dune(v):
    """A tuft of dune grass."""
    g = v.gen
    blades = []
    for k in range(v.detail(14, 8)):
        b = pieces.blade(g.uniform(0.35, 0.75), g.uniform(0.025, 0.045), bend=g.uniform(0.1, 0.5), segments=v.detail(3, 2))
        a = g.uniform(0, TAU)
        blades.append(b.at(T.translate(g.uniform(-0.08, 0.08), 0, g.uniform(-0.08, 0.08)), T.rotate_y(a)).shaded(g, 0.2))
    return Model("herbe_dune").add(merge(*blades), HERBE)


# ---------------------------------------------------------------------- stones and the shore
ROCHER_COTE = M("rocher_cote", 0xA49888, 0.92)
ROCHER_COTE_SOMBRE = M("rocher_cote_sombre", 0x897D70, 0.92)


def fit(mesh, lo, hi) -> Mesh:
    """The mesh stretched to fill exactly the box lo..hi: the room the scenes left for the model."""
    a, b = mesh.bounds()
    k = (np.asarray(hi) - lo) / (b - a)
    return mesh.displaced(lambda p: (p - a) * k + lo)


def crag(gen, size, subdivisions: int, cuts: int, sink: float) -> Mesh:
    """A broken rock of size (x, y, z) standing sink deep: a ball cut by planes, for flat faces and sharp
    edges, its top bleached and its foot wet."""
    ball = pieces.icosphere(1.0, subdivisions)
    p = ball.vertices * gen.uniform(0.86, 1.1, (len(ball.vertices), 1))
    for _ in range(cuts):
        n = gen.normal(size=3)
        n[1] = abs(n[1]) * 0.7
        n /= np.linalg.norm(n)
        p = p - np.maximum(p @ n - gen.uniform(0.56, 0.8), 0.0)[:, None] * n * 0.93
    foot = p[:, 1].min() * 0.55
    p[:, 1] = np.where(p[:, 1] < foot, foot - (foot - p[:, 1]) * 0.05, p[:, 1])
    lo, hi = p.min(axis=0), p.max(axis=0)
    p = (p - lo) / (hi - lo) * np.asarray(size) - (size[0] / 2, sink, size[2] / 2)
    m = Mesh(p, ball.faces, closed=ball.closed)

    def tone(c, n):
        if c[1] < 0.1 * size[1]:
            return (0.7, 0.7, 0.74)
        return (1.13, 1.11, 1.05) if n[1] > 0.55 else (1.0, 1.0, 1.0)

    return m.painted(tone).shaded(gen, 0.15)


@kit.model("rocher", variants=4, lods=2, ground=0.2, tags=TAGS + ("pierre",))
def rocher(v):
    """A rock of the shore, about knee high, set a little into the sand."""
    g = v.gen
    size = g.uniform((0.9, 0.5, 0.7), (1.6, 1.0, 1.3))
    room = pieces.rock(size, g, points=v.detail(28, 14), flat=0.25, sink=0.1).bounds()      # the first shape's box
    m = fit(crag(g, size, v.detail(2, 1), v.detail(10, 6), 0.1), *room)
    return Model("rocher").add(m, ROCHER_COTE_SOMBRE if v.index % 2 else ROCHER_COTE)


@kit.model("rocher_grand", variants=3, lods=2, ground=0.5, tags=TAGS + ("pierre",))
def rocher_grand(v):
    """A large rock made of several blocks leaning on one another."""
    g = v.gen
    rooms, shapes = [], []
    for k in range(int(g.integers(2, 4))):          # the first shape drawn whole, so that its box is kept
        s = g.uniform((1.6, 1.2, 1.4), (3.2, 2.6, 2.6)) * (1.0 if k == 0 else 0.7)
        a = g.uniform(0, TAU)
        d = 0.0 if k == 0 else g.uniform(0.8, 1.5)
        room = pieces.rock(s, g, points=v.detail(30, 16), flat=0.2, sink=0.4)
        place = (T.translate(d * math.cos(a), 0, d * math.sin(a)), T.rotate_y(g.uniform(0, TAU)),
                 T.rotate_z(g.uniform(-0.15, 0.15)))
        rooms.append(room.at(*place))
        shapes.append((s, place))
    blocks = [crag(g, s, 1, 7, 0.4).at(*place) for s, place in shapes]

    def seated(meshes):
        return merge(*meshes).displaced(lambda p: np.where(p[:, 1:2] < -0.4, p * (1, 0, 1) - (0, 0.4, 0), p))

    m = fit(seated(blocks), *seated(rooms).bounds())
    return Model("rocher_grand").add(m, ROCHER_COTE_SOMBRE if v.index == 2 else ROCHER_COTE)


@kit.model("galets", variants=3, tags=TAGS + ("pierre",))
def galets(v):
    """A scatter of fine gravel, no stone of it 4 cm across: scenery one does not think of taking
    (what is picked up is 'caillou')."""
    g = v.gen
    stones = []
    for _ in range(int(g.integers(14, 22))):
        s = g.uniform((0.016, 0.01, 0.014), (0.036, 0.018, 0.028))
        stones.append(pieces.rock(s, g, points=7, flat=0.35).at(
            T.translate(g.uniform(-0.25, 0.25), 0, g.uniform(-0.25, 0.25)), T.rotate_y(g.uniform(0, TAU))).shaded(g, 0.2))
    return Model("galets").add(merge(*stones), GALET)


CAILLOU = M("caillou", 0xEDE5D3, 0.85)


@kit.model("caillou", variants=3, tags=TAGS + ("pierre", "ressource"))
def caillou(v):
    """A pale stone of the size of a fist, the one that is picked up."""
    g = v.gen
    size = g.uniform((0.13, 0.09, 0.1), (0.16, 0.11, 0.13))
    stone = pieces.rock(size, g, points=16, flat=0.25).at(T.rotate_y(g.uniform(0, TAU)))
    return Model("caillou").add(stone.shaded(g, 0.12), CAILLOU)


@kit.model("bois_flotte", variants=4, lods=2, ground=0.04, tags=TAGS + ("ressource",))
def bois_flotte(v):
    """Driftwood bleached by the sea: a twisted log with broken branch stubs, lying along x."""
    g = v.gen
    L = g.uniform(1.2, 3.2)
    r = g.uniform(0.08, 0.17)
    xs = np.linspace(-L / 2, L / 2, v.detail(9, 5))
    path = np.stack((xs, np.full_like(xs, r) + g.normal(scale=0.02, size=len(xs)), g.normal(scale=0.06, size=len(xs))), axis=1)
    radii = r * (1 - 0.45 * (xs + L / 2) / L) * g.uniform(0.85, 1.1, len(xs))
    radii[-1] *= 0.6
    parts = [pieces.sweep(path, radii, sides=v.sides(7), start=g.uniform(0, 1))]
    for k in range(int(g.integers(1, 4))):
        i = int(g.integers(1, len(xs) - 1))
        base = path[i]
        d = np.array((g.uniform(-0.3, 0.6), g.uniform(0.2, 0.9), g.choice((-1, 1)) * g.uniform(0.3, 0.9)))
        d /= np.linalg.norm(d)
        length = g.uniform(0.2, 0.6)
        parts.append(pieces.sweep([base, base + d * length * 0.5, base + d * length], (radii[i] * 0.5, radii[i] * 0.35, 0.0),
                                  sides=v.sides(5)))
    m = merge(*parts).displaced(lambda p: np.where(p[:, 1:2] < 0, p * (1, 0, 1), p))
    m = m.painted(lambda c, n: (1, 1, 1) if (int(c[0] * 7) % 3) else (0.88, 0.86, 0.84)).shaded(g, 0.12)
    return Model("bois_flotte").add(m, BOIS_FLOTTE).rest()


@kit.model("coquillage", variants=4, tags=TAGS + ("ressource",))
def coquillage(v):
    """Shells: a conch, a scallop, a cowrie and a little spiral."""
    g = v.gen
    m = Model("coquillage")
    if v.index in (0, 3):                                     # a spiral shell (conch, top shell)
        turns = 3.2 if v.index == 0 else 4.5
        n = 34
        t = np.linspace(0, 1, n)
        length = 0.16 if v.index == 0 else 0.06
        grow = np.exp(np.log(0.05) * (1 - t))
        a = t * turns * TAU
        path = np.stack((np.cos(a) * grow * length * 0.35, (1 - t) * length * 0.9, np.sin(a) * grow * length * 0.35), axis=1)
        radii = grow * length * 0.28
        shell = pieces.sweep(path, radii, sides=7)
        knobs = []
        if v.index == 0:
            for k in range(6, n - 4, 3):
                knobs.append(pieces.cone(radii[k] * 0.35, radii[k] * 0.9, 5).at(T.translate(*path[k]), T.translate(0, radii[k] * 0.6, 0)))
        shell = merge(shell, *knobs).at(T.rotate_x(math.pi / 2 * 0.95))
        lo, _ = shell.bounds()
        m.add(shell.moved(0, -lo[1], 0).shaded(g, 0.15), COQUILLE if v.index == 0 else COQUILLE_ROSE)
    elif v.index == 1:                                        # a ribbed scallop
        ribs, n = 14, 2 * 14
        pts, faces = [(0.0, 0.012, -0.04)], []
        for k in range(n + 1):
            a = math.pi * (0.12 + 0.76 * k / n)
            r = 0.09 * (1.0 if k % 2 == 0 else 0.97)
            y = 0.012 + 0.018 * math.sin(math.pi * k / n) + (0.004 if k % 2 == 0 else 0.0)
            pts.append((math.cos(a) * r, y, math.sin(a) * r - 0.04))
        for k in range(n):
            faces.append((0, k + 2, k + 1))
        top = pieces.Mesh(np.array(pts), faces, closed=False)
        bottom = top.displaced(lambda p: p * (1, 0, 1)).flipped()
        ear = pieces.extrude([(-0.025, -0.05), (0.025, -0.05), (0.012, -0.03), (-0.012, -0.03)], 0.006)
        shell = merge(top, bottom, ear)
        shell.closed = False
        m.add(shell.painted(lambda c, n_: (1.0, 0.9, 0.85) if int((math.atan2(c[2] + 0.04, c[0]) / math.pi) * ribs) % 2 else (1, 1, 1)),
              Material("coquille_st_jacques", 0xE9B38E, roughness=0.5, double_sided=True))
    else:                                                     # a glossy spotted cowrie
        body = pieces.icosphere(1.0, 2).at(T.scale(0.035, 0.024, 0.055)).displaced(
            lambda p: np.where(p[:, 1:2] < 0, p * (1, 0.3, 1), p))
        lo, _ = body.bounds()
        body = body.moved(0, -lo[1], 0)
        body = body.painted(lambda c, n_: (0.55, 0.38, 0.25) if noise.value3(c * 120, 3) > 0.62 else (1, 1, 1))
        m.add(body, NACRE)
    return m


CALICE = M("calice_coco", 0x55522A, 0.85, double_sided=True)


@kit.model("noix_de_coco", variants=3, tags=TAGS + ("ressource",))
def noix_de_coco(v):
    """A coconut in its husk: ripe and brown, green, or split open. Three ribs, the cup of its stalk."""
    g = v.gen
    ball = pieces.icosphere(1.0, 2)
    p = ball.vertices.copy()
    a = np.arctan2(p[:, 2], p[:, 0])
    rib = 1.0 + 0.085 * np.cos(3 * a) * (1.0 - p[:, 1] ** 2)
    p[:, 0] *= rib * 0.118
    p[:, 2] *= rib * 0.118
    p[:, 1] = p[:, 1] * 0.142 - np.maximum(-p[:, 1] - 0.55, 0.0) * 0.045      # drawn to a point below
    nut = Mesh(p, ball.faces, closed=ball.closed).jittered(0.004, g)
    stripes = g.uniform(0.8, 1.28, 18)
    nut = nut.painted(lambda c, n: (stripes[int((math.atan2(c[2], c[0]) + math.pi) / TAU * 17.99)],) * 3).shaded(g, 0.1)
    lo, _ = nut.bounds()
    top = 0.14
    cup = []
    for k in range(6):
        t = k * TAU / 6 + g.uniform(-0.2, 0.2)
        pts = [(0.0, top + 0.012, 0.0), (0.055 * math.cos(t - 0.5), top - 0.008, 0.055 * math.sin(t - 0.5)),
               (0.092 * math.cos(t), top - 0.034, 0.092 * math.sin(t)), (0.055 * math.cos(t + 0.5), top - 0.008, 0.055 * math.sin(t + 0.5))]
        cup.append(Mesh(np.array(pts), [(0, 2, 1), (0, 3, 2)], closed=False))
    stalk = pieces.cylinder(0.014, 0.034, 6).moved(0, top - 0.004, 0)
    m = Model("noix_de_coco")
    if v.index < 2:
        lie = T.compose(T.translate(0, -lo[1] * 0.0 + 0.125, 0), T.rotate_y(g.uniform(0, TAU)), T.rotate_z(math.pi / 2 * 0.82))
        m.add(nut.at(lie), NOIX if v.index == 0 else NOIX_VERTE)
        m.add(merge(*cup).at(lie), CALICE)
        m.add(stalk.at(lie), CALICE)
    else:
        lift = -lo[1]
        half = nut.displaced(lambda q: np.minimum(q, (9, 0.012, 9))).moved(0, lift, 0)
        m.add(half, NOIX)
        cut = lift + 0.012
        m.add(pieces.torus(0.098, 0.011, 16, 5).moved(0, cut, 0), Material("chair_coco", 0xF4EEE2, roughness=0.6))
        m.add(pieces.cylinder(0.094, 0.006, 16).moved(0, cut - 0.004, 0), Material("lait_coco", 0xD8D2C4, roughness=0.25))
    return m.rest()


# ---------------------------------------------------------------------- the wreck
def crate(gen, size: float = 0.75) -> list:
    """A banded crate standing on y = 0: [(mesh, material)]."""
    s = size
    body = pieces.box(s, s * 0.8, s * 0.9, bevel=0.02).shaded(gen, 0.15)
    bands = []
    for y in (0.04, s * 0.8 - 0.04):
        for a in range(4):
            w = s if a % 2 == 0 else s * 0.9
            bands.append(pieces.box(w + 0.03, 0.07, 0.05).at(T.rotate_y(a * math.pi / 2),
                                                             T.translate(0, y - 0.035, (s * 0.9 if a % 2 == 0 else s) / 2)))
    for a in (0, 2):
        bands.append(pieces.beam((-s * 0.42, 0.1, s * 0.46), (s * 0.42, s * 0.7, s * 0.46), 0.07, 0.03)
                     .at(T.rotate_y(a * math.pi / 2)) if a == 0 else
                     pieces.beam((-s * 0.42, 0.1, -s * 0.46), (s * 0.42, s * 0.7, -s * 0.46), 0.07, 0.03))
    return [(body, PLANCHE_CLAIRE), (merge(*bands).shaded(gen, 0.1), PLANCHE_SOMBRE)]


def barrel(gen) -> list:
    """A barrel standing on y = 0: [(mesh, material)]."""
    body = pieces.lathe([(0.28, 0.0), (0.33, 0.2), (0.35, 0.4), (0.33, 0.6), (0.28, 0.8)], 12)
    body = body.painted(lambda c, n: (1, 1, 1) if int((math.atan2(c[2], c[0]) + 4) * 12 / TAU) % 2 else (0.86,) * 3)
    hoops = [pieces.torus(0.335, 0.02, 12, 4).moved(0, y, 0) for y in (0.14, 0.66)]
    return [(body.shaded(gen, 0.1), PLANCHE), (merge(*hoops), FER)]


def put(node, parts, *at):
    for mesh, mat in parts:
        node.add(mesh, mat, *at)


# What each state of the wreck keeps, as it is taken apart for its wood, ropes and canvas.
WRECK_STATES = (
    None,                                                                       # the whole wreck
    ("fond", "membrures", "quille", "lisses", "pont", "gaillard", "tableau", "vitres", "mat", "cale",
     "planches", "cargaison", "epars", "ancre", "sable"),                      # the planking taken off
    ("fond", "membrures", "quille", "tableau", "souche", "planches", "epars", "ancre", "sable"),   # the decks too
    ("quille", "chicots", "souche", "ancre", "sable", "copeaux"),              # the keel and a few ribs
)


def wreck(v, name: str, state: int) -> Model:
    """The wreck in one of its states. Every state draws the same numbers and is moved as the whole
    one is: each part stands where it stood."""
    g = v.gen
    close = v.lod == 0
    L, B, D = 20.0, 6.2, 4.2
    half_beam, gunwale = pieces.hull_shape(L, B, D)
    ship = Model("coque")
    groups = []                                  # one name per part of the ship, then of the wreck

    def mark(group, parts=ship.root.parts):
        groups.extend([group] * (len(parts) - len(groups)))

    def on_hull(x, s, inset=0.0):
        return np.array((x, gunwale(x) * abs(s) ** 2.2 + inset * (1 - abs(s)),
                         math.copysign(max(half_beam(x), 0.2) * abs(s) - inset * abs(s), s)))

    # Planking: each strake breaks off at its own place; some have a hole.
    edges = (0.0, 0.16, 0.3, 0.43, 0.55, 0.66, 0.76, 0.85, 0.93, 1.0)
    if not close:
        edges = (0.0, 0.3, 0.55, 0.76, 0.93, 1.0)
    pale, dark, weed = [], [], []
    for side in (-1, 1):
        for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
            end = g.uniform(-0.06, 0.15) - 0.05 * (k % 3 == 2)
            spans = [(-0.5, end)]
            if k in (3, 4, 6):
                hole = g.uniform(-0.3, -0.08)
                width = g.uniform(0.05, 0.13) * (1.6 if k == 4 else 1.0)
                spans = [(-0.5, hole - width / 2), (hole + width / 2, max(end, hole + width / 2 + 0.04))]
            for x0, x1 in spans:
                plank = pieces.strake(L, B, D, side * a if side > 0 else side * b, side * b if side > 0 else side * a,
                                      x0, x1, thickness=0.14, stations=v.detail(14, 7), lap=0.035,
                                      splinter=0.3 if x1 > -0.45 else 0.0, gen=g)
                k_ = float(g.uniform(0.8, 1.12))
                plank = plank.painted((k_, k_, k_)).shaded(g, 0.09)
                (weed if a < 0.3 else dark if k in (7,) else pale).append(plank)
    ship.add(merge(*pale), PLANCHE)
    ship.add(merge(*dark), PLANCHE_SOMBRE)
    mark("bordage")
    ship.add(merge(*weed).painted((0.66, 0.78, 0.6)), PLANCHE_SOMBRE)
    mark("fond")
    # Ribs, bare and broken past the planking, and the keel.
    ribs = []
    for k, x in enumerate(np.arange(-L * 0.44, L * 0.43, v.detail(1.05, 2.1))):
        for side in (-1, 1):
            top = 1.0
            if x > L * 0.1:
                top = g.uniform(0.45, 1.0)
            s_ = np.linspace(0.03, top, v.detail(9, 5))
            path = [on_hull(x, side * u, inset=0.2) for u in s_]
            if x > -L * 0.02 and top > 0.9:
                path.append(path[-1] + (g.uniform(-0.15, 0.15), g.uniform(0.3, 0.8), -side * g.uniform(0.0, 0.2)))
            radius = np.linspace(0.14, 0.09, len(path))
            radius[-1] = 0.02 if x > L * 0.1 else 0.085
            ribs.append(pieces.sweep(path, radius, sides=4, start=0.125))
    ship.add(merge(*ribs).shaded(g, 0.16), MEMBRURE)
    mark("membrures")
    ship.add(pieces.beam((-L / 2, 0.02, 0), (L * 0.4, 0.02, 0), 0.36).shaded(g, 0.1), PLANCHE_SOMBRE)
    ship.add(pieces.beam((L * 0.39, 0.02, 0), (L * 0.47, 0.7, 0.1), 0.3, top_scale=0.3), PLANCHE_SOMBRE)
    mark("quille")
    # Gunwale rails and the wale, following the lines of the hull up to where they broke.
    rails = []
    for side, stop in ((-1, 0.11), (1, -0.04)):
        for s_, r in ((1.0, 0.15), (0.78, 0.1)):
            xs = np.linspace(-L / 2, L * (stop if s_ == 1.0 else stop + 0.03), v.detail(12, 6))
            rails.append(pieces.sweep([on_hull(x, side * s_, inset=-0.05) for x in xs], r, sides=4, start=0.125))
    ship.add(merge(*rails).shaded(g, 0.1), PLANCHE_SOMBRE)
    mark("lisses")
    # The main deck: beams across, some still planked.
    beams, deck = [], []
    for k, x in enumerate(np.arange(-L * 0.24, L * 0.14, 1.25)):
        y = gunwale(x) * 0.6
        b = half_beam(x) * 0.8
        broken = 1.0 if k % 3 else g.uniform(0.1, 0.5)
        beams.append(pieces.beam((x, y, -b), (x + g.uniform(-0.1, 0.1), y - (1 - broken) * 0.5, -b + 2 * b * broken), 0.17))
    for z in np.arange(-2.0, 0.4, 0.36):
        x1 = -L * 0.24 + g.uniform(0.6, 3.6)
        deck.append(pieces.plank(x1 + L * 0.24, 0.33, 0.07, g, wobble=0.06)
                    .moved((x1 - L * 0.24) / 2, gunwale(-3) * 0.6 + 0.12, z).shaded(g, 0.12))
    ship.add(merge(*beams).shaded(g, 0.12), PLANCHE_SOMBRE)
    ship.add(merge(*deck), PLANCHE_CLAIRE)
    mark("pont")
    # The quarterdeck: its floor, its front wall with a door, a rail with balusters.
    xa, xb = -L * 0.5 + 0.1, -L * 0.26
    floor = gunwale(xb) * 0.9
    planks = []
    for z in np.arange(-2.2, 2.3, 0.34):
        front = xb + g.uniform(-0.25, 0.25)
        planks.append(pieces.plank(front - xa, 0.32, 0.07, g, wobble=0.03).moved((front + xa) / 2, floor, z).shaded(g, 0.12))
    ship.add(merge(*planks), PLANCHE_CLAIRE)
    bw = half_beam(xb) * 0.93
    wall = plank_wall(g, 2 * bw, floor - 0.4, board=0.3, thickness=0.07, openings=((-0.55, 0.55, 0.0, 1.9),))
    ship.add(wall, PLANCHE, T.translate(xb - 0.1, 0.45, 0), T.rotate_y(math.pi / 2))
    ship.add(merge(*[pieces.beam((xb - 0.05, 0.5, z), (xb - 0.05, floor + 0.1, z), 0.14) for z in (-0.6, 0.6, -bw, bw)]),
             PLANCHE_SOMBRE)
    balusters = []
    for side in (-1, 1):
        xs = np.linspace(xa, xb, 9)
        top = [on_hull(x, side, inset=0.1) + (0, 0.95, 0) for x in xs]
        for i, x in enumerate(xs):
            if (i + side) % 4:
                base = on_hull(x, side, inset=0.1)
                balusters.append(pieces.beam(base, base + (0, 0.95, 0), 0.09, sides=5))
        balusters.append(pieces.sweep(top[:6 if side > 0 else 9], 0.09, sides=4, start=0.125))
    ship.add(merge(*balusters).shaded(g, 0.12), POTEAU)
    mark("gaillard")
    # The transom, its three windows and the rudder.
    sx = np.linspace(-1, 1, 15)
    outline = [(half_beam(xa) * u, gunwale(xa) * abs(u) ** 2.2) for u in sx]
    outline.append((0.0, gunwale(xa) + 0.25))
    ship.add(pieces.section(outline, 0.22).shaded(g, 0.1), PLANCHE, T.translate(xa - 0.1, 0, 0))
    mark("tableau")
    frames, panes = [], []
    for z in (-1.35, 0.0, 1.35):
        wy = gunwale(xa) * 0.7
        panes.append(pieces.box(0.08, 0.8, 0.75).moved(xa - 0.2, wy - 0.4, z))
        for dz in (-0.43, 0.0, 0.43):
            frames.append(pieces.box(0.08, 0.9, 0.07 if dz else 0.04).moved(xa - 0.25, wy - 0.45, z + dz))
        for dy in (-0.45, 0.0, 0.45):
            frames.append(pieces.box(0.08, 0.07 if dy else 0.04, 0.95).moved(xa - 0.25, wy + dy - 0.03, z))
    ship.add(merge(*panes), Material("vitre_sombre", 0x1C2630, roughness=0.12, metallic=0.3))
    ship.add(merge(*frames).shaded(g, 0.1), PLANCHE_CLAIRE)
    ship.add(pieces.box(0.1, 0.55, 3.6, bevel=0.03).moved(xa - 0.24, gunwale(xa) * 0.3, 0).shaded(g, 0.1),
             Material("plaque", 0x2F5A62, roughness=0.7))
    mark("vitres")
    ship.add(pieces.box(0.22, 3.4, 1.2, bevel=0.04).shaded(g, 0.1), PLANCHE_SOMBRE, T.translate(xa - 0.55, 0.15, 0))
    mark("tableau")
    # The broken mast, its splinters, the yard with its torn sail and the rigging.
    mx = -L * 0.1
    head = np.array((mx, gunwale(mx) + 6.6, 0.0))
    ship.add(pieces.beam((mx, 0.2, 0), head, 0.44, sides=v.sides(9), top_scale=0.72).shaded(g, 0.1), PLANCHE_SOMBRE)
    splinters = [pieces.cone(g.uniform(0.05, 0.11), g.uniform(0.3, 0.9), 4)
                 .at(T.translate(*(head + (g.uniform(-0.09, 0.09), -0.05, g.uniform(-0.09, 0.09)))),
                     T.rotate_z(g.uniform(-0.25, 0.25))) for _ in range(5)]
    ship.add(merge(*splinters), PLANCHE_CLAIRE)
    ship.add(merge(*[pieces.torus(0.22, 0.035, 10, 4).moved(mx, gunwale(mx) + y, 0) for y in (0.6, 2.4, 5.3)]), FER)
    yard_y = gunwale(mx) + 5.6
    ship.add(pieces.beam((mx - 0.3, yard_y - 0.5, -3.2), (mx - 0.3, yard_y + 0.35, 3.3), 0.19, sides=v.sides(7)),
             PLANCHE_SOMBRE)
    sail = pieces.sail(5.6, 4.2, belly=0.9, cols=v.detail(11, 5), rows=v.detail(9, 4), gen=g, torn=0.5, sag=0.55)
    ship.add(sail.shaded(g, 0.09), VOILE_SALE, T.translate(mx - 0.3, yard_y - 4.25, 0.05), T.rotate_y(math.pi / 2),
             T.rotate_z(0.13))
    lines = []
    for side in (-1, 1):
        anchors = []
        for x in (mx - 2.6, mx - 1.7, mx - 0.8):
            foot = on_hull(x, side, inset=0.05)
            anchors.append(foot)
            lines.append(pieces.rope(foot, head - (0, 0.3, 0), 0.032, sag=0.05 if side < 0 else 0.35, segments=v.detail(8, 3),
                                     sides=4))
        if close:
            for t in np.linspace(0.12, 0.62, 8):
                ends = [a + (head - (0, 0.3, 0) - a) * t for a in (anchors[0], anchors[-1])]
                lines.append(pieces.rope(ends[0], ends[1], 0.02, sag=0.06 if side < 0 else 0.25, segments=4, sides=3))
    lines.append(pieces.rope(head - (0, 0.8, 0), (mx + 4.6, gunwale(mx) * 0.5, 1.9), 0.03, sag=1.4,
                             segments=v.detail(12, 5), sides=4))
    for z, length in ((-2.6, 2.6), (2.9, 3.4)):
        lines.append(pieces.rope((mx - 0.3, yard_y, z), (mx - 0.2 + g.uniform(-0.4, 0.4), yard_y - length, z * 1.05),
                                 0.028, sag=0.15, segments=v.detail(6, 3), sides=4))
    ship.add(merge(*lines), CORDE)
    mark("mat")
    # Cargo left in the hold.
    for x, z, turn in ((-3.6, -1.1, 0.3), (-2.6, -1.5, -0.5), (-3.3, -0.3, 1.1)):
        put(ship.root, crate(g, 0.95), T.translate(x, gunwale(x) * 0.28, z), T.rotate_y(turn))
    for x, z, lay in ((-0.9, -0.9, 0.0), (0.4, -1.2, 1.4)):
        put(ship.root, barrel(g), T.translate(x, gunwale(x) * 0.3, z), T.rotate_z(lay))
    mark("cale")

    # Lay her on her side, half buried: the decks face +z.
    m = Model("epave")
    tilt = T.compose(T.rotate_x(0.58), T.rotate_z(0.05))
    lowest = min(float(T.apply(tilt, mesh.vertices)[:, 1].min()) for mesh, _ in ship.root.parts)
    tilt = T.translate(0, -1.0 - lowest, 0) @ tilt                  # one metre of her is in the sand
    for mesh, mat in ship.root.parts:
        m.add(mesh, mat, tilt)
    laid = m.root.parts

    # On the sand: planks torn from the bow, cargo, the fallen topmast, the anchor, weed, drifts.
    for k in range(v.detail(11, 6)):
        p = pieces.plank(g.uniform(1.0, 3.0), 0.3, 0.07, g, wobble=0.09).shaded(g, 0.12)
        m.add(p, PLANCHE if k % 3 else PLANCHE_CLAIRE,
              T.translate(g.uniform(1.0, 8.5), g.uniform(0.0, 0.08), g.uniform(-3.5, 4.5)), T.rotate_y(g.uniform(0, TAU)),
              T.rotate_x(g.uniform(-0.1, 0.1)), T.rotate_z(g.uniform(-0.12, 0.12)))
    mark("planches", laid)
    put(m.root, barrel(g), T.translate(2.6, 0.22, 5.2), T.rotate_y(0.7), T.rotate_z(math.pi / 2), T.translate(0, -0.4, 0))
    put(m.root, crate(g, 0.85), T.translate(-1.6, -0.12, 5.4), T.rotate_y(0.5), T.rotate_z(0.14))
    put(m.root, crate(g, 0.6), T.translate(-0.6, -0.1, 5.9), T.rotate_y(-0.3), T.rotate_x(-0.1))
    mark("cargaison", laid)
    m.add(pieces.beam((1.0, 0.22, 3.4), (7.6, 0.16, 4.9), 0.34, sides=v.sides(8), top_scale=0.6).shaded(g, 0.1),
          PLANCHE_SOMBRE)
    m.add(merge(pieces.rope((2.0, 0.35, 3.6), (4.0, 0.06, 6.0), 0.03, sag=0.1),
                pieces.rope((4.0, 0.06, 6.0), (6.8, 0.3, 4.7), 0.03, sag=0.12),
                *[pieces.torus(0.34 - k * 0.02, 0.035, 14, 4).moved(-3.2, 0.04 + k * 0.055, 5.0) for k in range(4)]), CORDE)
    mark("epars", laid)
    # The anchor, leaning against a drift.
    a = Model("ancre")
    a.add(pieces.beam((0, 0, 0), (0, 1.9, 0), 0.15, sides=6), FER)
    a.add(pieces.sweep([(-0.75, 0.55, 0), (-0.55, 0.14, 0), (0, -0.02, 0), (0.55, 0.14, 0), (0.75, 0.55, 0)],
                       (0.02, 0.09, 0.12, 0.09, 0.02), sides=5), FER)
    a.add(merge(*[pieces.hull([(sx * 0.75, 0.62, 0), (sx * 0.56, 0.3, 0.07), (sx * 0.56, 0.3, -0.07), (sx * 0.92, 0.3, 0)])
                  for sx in (-1, 1)]), FER)
    a.add(pieces.torus(0.19, 0.04, 10, 5).at(T.rotate_x(math.pi / 2)).moved(0, 2.04, 0), ROUILLE)
    a.add(pieces.beam((-0.55, 1.62, 0), (0.55, 1.62, 0), 0.13), PLANCHE_SOMBRE)
    for mesh, mat in a.root.parts:
        m.add(mesh.shaded(g, 0.15), mat, T.translate(-7.3, -0.18, 5.0), T.rotate_y(0.35), T.rotate_z(-0.42),
              T.rotate_x(-0.18))
    mark("ancre", laid)
    drifts = []
    for x, z, w, h, d in ((-8.4, 1.9, 4.6, 0.34, 2.8), (-5.4, 2.4, 5.6, 0.45, 3.2), (-2.0, 2.6, 5.0, 0.34, 2.8),
                          (1.0, 1.8, 4.0, 0.24, 2.6), (-7.4, 4.8, 2.6, 0.16, 2.0), (-9.6, -0.6, 3.0, 0.42, 3.6),
                          (-4.2, -0.8, 5.6, 0.26, 2.4)):
        drifts.append(pieces.blob(1.0, g, subdivisions=v.detail(2, 1), lumpiness=0.1, squash=1.0)
                      .at(T.translate(x, -0.06, z), T.scale(w / 2, h, d / 2)).displaced(
                          lambda p: np.where(p[:, 1:2] < -0.12, p * (1, 0, 1) - (0, 0.12, 0), p)))
    m.add(merge(*drifts).shaded(g, 0.025), SABLE)
    mark("sable", laid)
    strands = []
    for k in range(v.detail(46, 16)):
        x = g.uniform(-9.5, 0.5)
        root = T.apply(tilt, on_hull(x, g.uniform(0.3, 0.55), inset=-0.2)[None])[0]
        blade = pieces.blade(g.uniform(0.35, 0.9), g.uniform(0.05, 0.11), bend=g.uniform(0.15, 0.4), segments=3)
        strands.append(blade.at(T.translate(*root), T.rotate_y(g.uniform(0, TAU)), T.rotate_x(math.pi * 0.93))
                       .shaded(g, 0.2))
    m.add(merge(*strands), ALGUE)
    mark("algues", laid)
    if state == 0:
        m.socket("carnet", T.translate(*T.apply(tilt, np.array(((-6.2, gunwale(-6.2) * 0.9 + 0.15, -0.4),)))[0]))
    lo, hi = m.bounds()
    m.rest(sink=-float(lo[1]), centre=True)                           # centred, the sand stays at y = 0
    if state == 0:
        return m

    other = Model(name)
    settle = T.scale(1.0, (1.0, 1.0, 0.45, 0.3)[state], 1.0)          # less sand heaped as the hull goes
    other.root.parts = [(mesh.transformed(settle) if group == "sable" else mesh, mat)
                        for (mesh, mat), group in zip(m.root.parts, groups) if group in WRECK_STATES[state]]
    move = T.translate(-(lo[0] + hi[0]) / 2, 0.0, -(lo[2] + hi[2]) / 2)
    cut = noise.rng(5)                                                # what the saw leaves: its own numbers

    def add(mesh, mat):
        other.add(mesh, mat, move)

    if state >= 2:                                                    # the mast is felled: a stump stays
        add(pieces.beam((mx, 0.2, 0), (mx, 1.9 if state == 2 else 0.9, 0), 0.44, sides=v.sides(9), top_scale=0.92)
            .at(tilt).shaded(cut, 0.1), PLANCHE_SOMBRE)
    if state == 3:
        stubs, chips = [], []
        for x in np.arange(-L * 0.42, L * 0.4, 2.1):
            for side in (-1, 1):
                top = cut.uniform(0.2, 0.75)
                path = [on_hull(x, side * u, inset=0.2) for u in np.linspace(0.03, top, v.detail(7, 4))]
                stubs.append(pieces.sweep(path, np.linspace(0.15, 0.11, len(path)), sides=4, start=0.125))
        add(merge(*stubs).at(tilt).shaded(cut, 0.16), MEMBRURE)
        for _ in range(v.detail(26, 10)):
            chip = pieces.plank(cut.uniform(0.2, 0.7), cut.uniform(0.07, 0.16), 0.05, cut, wobble=0.05)
            chips.append(chip.at(T.translate(cut.uniform(-7.5, 4.0), 0.03, cut.uniform(0.6, 5.5)),
                                 T.rotate_y(cut.uniform(0, TAU))).shaded(cut, 0.15))
        add(merge(*chips), PLANCHE_CLAIRE)
    return other


WRECK_SEED = sum((i + 1) * ord(c) for i, c in enumerate("epave"))

# Her own wood, bleached and greyed by the sea, with the sheen of the wet: the planks of a new boat,
# seen from close on their shaded side, are nearly black, and one does not see what one strikes.
EPAVE_BOIS = {wood.name: M(f"epave_{wood.name}", colour, 0.7) for wood, colour in (
    (PLANCHE, 0xB59F85), (PLANCHE_CLAIRE, 0xCCB99C), (PLANCHE_SOMBRE, 0x968574), (MEMBRURE, 0xA5917C))}


def weathered(model: Model) -> Model:
    """The model with the woods of the wreck in place of those of the boats."""
    for node, _ in model.root.walk():
        node.parts = [(mesh, EPAVE_BOIS.get(material.name, material)) for mesh, material in node.parts]
    return model


@kit.model("epave", lods=2, ground=1.1, tags=TAGS + ("epave",))
def epave(v):
    """The ship that brought the player: her stern lies on her side in the sand, the bow torn away;
    splintered planks over bare ribs, the deck and the stern windows, a broken mast, a torn sail,
    slack rigging, her cargo, her anchor, sand and weed. Seen from +z, one looks into her. The
    first of four states, all with the same origin."""
    return weathered(wreck(v, "epave", 0))


@kit.model("epave_sans_bordage", lods=2, ground=1.1, seed=WRECK_SEED, tags=TAGS + ("epave",))
def epave_sans_bordage(v):
    """The wreck once her planking is taken off: bare ribs over the deck, the mast still standing."""
    return weathered(wreck(v, "epave_sans_bordage", 1))


@kit.model("epave_sans_pont", lods=2, ground=1.1, seed=WRECK_SEED, tags=TAGS + ("epave",))
def epave_sans_pont(v):
    """The wreck without her decks, mast felled: ribs, keel and stern."""
    return weathered(wreck(v, "epave_sans_pont", 2))


@kit.model("epave_quille", lods=2, ground=1.1, seed=WRECK_SEED, tags=TAGS + ("epave",))
def epave_quille(v):
    """What is left in the end: the keel, the stumps of a few ribs, the anchor, chips on the sand."""
    return weathered(wreck(v, "epave_quille", 3))


def washed_crate(m, gen, turn) -> None:
    """A crate the sea gave back: slats with the dark showing between, corner posts, nails, rope handles,
    one slat sprung."""
    w, h, d = 0.76, 0.6, 0.66
    core = pieces.box(w - 0.07, h - 0.06, d - 0.07).moved(0, 0.03, 0)
    posts, slats, nails = [], [], []
    for sx in (-1, 1):
        for sz in (-1, 1):
            posts.append(pieces.box(0.075, h + 0.015, 0.075, bevel=0.01).moved(sx * (w / 2 - 0.03), 0, sz * (d / 2 - 0.03)))
    for face, (wide, deep) in enumerate(((w, d), (d, w), (w, d), (d, w))):
        spin = T.rotate_y(face * math.pi / 2)
        for k in range(3):
            y = 0.035 + k * 0.192
            tilt = 0.11 if face == 0 and k == 2 else 0.0
            slats.append(pieces.box(wide - 0.11, 0.163, 0.028, bevel=0.006)
                         .at(spin, T.translate(0, y + (0.015 if tilt else 0.0), deep / 2 - 0.015), T.rotate_z(tilt)))
            for x in (-wide / 2 + 0.035, wide / 2 - 0.035):
                nails.append(pieces.box(0.018, 0.018, 0.012).at(spin, T.translate(x, y + 0.075, deep / 2 + 0.008)))
        if face == 0:
            slats.append(pieces.beam((-wide / 2 + 0.08, 0.09, deep / 2 + 0.012), (wide / 2 - 0.08, h - 0.12, deep / 2 + 0.012),
                                     0.075, 0.022).at(spin))
    lid = [pieces.box(w + 0.02, 0.035, d / 4 - 0.012, bevel=0.008).moved(0, h + 0.004, (k - 1.5) * d / 4) for k in range(4)]
    cleats = [pieces.box(0.07, 0.025, d + 0.03).moved(x, h + 0.038, 0) for x in (-w / 2 + 0.09, w / 2 - 0.09)]
    handles = [pieces.torus(0.075, 0.014, 10, 5).at(T.translate(x * (w / 2 + 0.012), h * 0.56, 0), T.rotate_z(math.pi / 2))
               for x in (-1, 1)]
    for part, material, amount in ((core.painted((0.45,) * 3), PLANCHE_SOMBRE, 0.0), (merge(*posts, *cleats), PLANCHE_SOMBRE, 0.12),
                                   (merge(*slats, *lid), PLANCHE_CLAIRE, 0.26), (merge(*nails), FER, 0.0),
                                   (merge(*handles), CORDE, 0.1)):
        m.add(part.shaded(gen, amount) if amount else part, material, turn)


@kit.model("debris", variants=4, ground=0.05, tags=TAGS + ("epave", "ressource"))
def debris(v):
    """What the sea brings back from the wreck: a crate, a barrel, a bundle of planks, a coil of rope."""
    g = v.gen
    m = Model("debris")
    if v.index == 0:
        washed_crate(m, g, T.rotate_y(0.3))
    elif v.index == 1:
        lie = T.compose(T.translate(0, 0.33, 0), T.rotate_z(math.pi / 2), T.translate(0, -0.4, 0))
        put(m.root, barrel(g), lie)
    elif v.index == 2:
        for k in range(5):
            p = pieces.plank(g.uniform(1.6, 2.4), 0.26, 0.05, g, wobble=0.05).shaded(g, 0.1)
            m.add(p, PLANCHE if k % 2 else PLANCHE_CLAIRE, T.translate(g.uniform(-0.2, 0.2), 0.05 * (k // 2), (k - 2) * 0.24),
                  T.rotate_y(g.uniform(-0.15, 0.15)))
        m.add(pieces.torus(0.2, 0.025, 10, 4).at(T.rotate_z(0.05)).moved(0.35, 0.17, 0.05), CORDE)
    else:
        coils = [pieces.torus(0.26 - k * 0.012, 0.03, 14, 5).moved(0, 0.03 + k * 0.05, 0) for k in range(5)]
        m.add(merge(*coils).shaded(g, 0.1), CORDE)
    return m


# ---------------------------------------------------------------------- the camp
def flame(gen, height: float, width: float, lean, sides: int = 6) -> Mesh:
    """A tongue of fire: a twisting spindle from the ground to a tip."""
    t = np.linspace(0, 1, 6)
    wave = gen.uniform(0, TAU)
    path = np.stack((lean[0] * t ** 1.5 + 0.03 * np.sin(t * 5 + wave) * t, height * t,
                     lean[1] * t ** 1.5 + 0.03 * np.cos(t * 4 + wave) * t), axis=1)
    return pieces.sweep(path, width * np.array((0.55, 1.0, 0.86, 0.55, 0.26, 0.0)), sides=sides, start=gen.uniform(0, 1))


COOKING_STONE = 0.27          # the top of the flat stone of the fire


@kit.model("feu_de_camp", ground=0.05, tags=TAGS + ("camp",))
def feu_de_camp(v):
    """A fire ringed with stones, in two states kept as separate nodes (show one of them): 'allume'
    (a cone of burning logs, embers, and the flames in its child 'flammes') and 'eteint' (charred
    logs fallen in the ash)."""
    g = v.gen
    m = Model("feu_de_camp")
    stones = []
    for k in range(11):
        a = k * TAU / 11 + g.uniform(-0.08, 0.08)
        s = g.uniform((0.2, 0.15, 0.24), (0.3, 0.25, 0.34))
        stones.append(pieces.rock(s, g, points=16, flat=0.3, sink=0.03)
                      .at(T.translate(0.62 * math.cos(a), 0, 0.62 * math.sin(a)), T.rotate_y(-a))
                      .painted((float(g.uniform(0.8, 1.15)),) * 3).shaded(g, 0.16))
    m.add(merge(*stones), PIERRE_SOMBRE)
    m.add(pieces.cylinder(0.55, 0.025, 14).shaded(g, 0.25), CENDRE)
    m.add(merge(*[pieces.rock((0.09, 0.04, 0.08), g, points=8).moved(0.82 * math.cos(a), 0.0, 0.82 * math.sin(a))
                  for a in g.uniform(0, TAU, 9)]).shaded(g, 0.25), GALET)

    lit = m.child("allume")
    logs = []
    for k in range(7):
        a = k * TAU / 7 + g.uniform(-0.15, 0.15)
        foot = np.array((0.47 * math.cos(a), 0.05, 0.47 * math.sin(a)))
        tip = np.array((-0.05 * math.cos(a + 0.4), g.uniform(0.56, 0.72), -0.05 * math.sin(a + 0.4)))
        logs.append(pieces.sweep([foot, (foot + tip) / 2 + g.uniform(-0.02, 0.02, 3), tip],
                                 (g.uniform(0.065, 0.085), 0.062, 0.035), sides=7))
    charred = merge(*logs).painted(lambda c, n: (1, 1, 1) if math.hypot(c[0], c[2]) > 0.27 else (0.4, 0.3, 0.27))
    lit.add(charred.shaded(g, 0.14), BUCHE)
    embers = [pieces.rock((0.11, 0.07, 0.1), g, points=8).moved(r * math.cos(a), 0.02, r * math.sin(a))
              for r, a in zip(g.uniform(0.0, 0.3, 14), g.uniform(0, TAU, 14))]
    lit.add(merge(*embers[:8]), BRAISE)
    lit.add(merge(*embers[8:]).shaded(g, 0.3), CHARBON)
    flames = lit.child("flammes")
    outer = [flame(g, g.uniform(0.55, 0.95), g.uniform(0.075, 0.12), (0.09 * math.cos(k * 1.3), 0.09 * math.sin(k * 1.3)))
             .moved(0.13 * math.cos(k * TAU / 5), 0.04, 0.13 * math.sin(k * TAU / 5)) for k in range(5)]
    flames.add(merge(*outer), FLAMME)
    flames.add(merge(flame(g, 0.66, 0.11, (0.02, 0.02)).moved(0, 0.03, 0),
                     flame(g, 0.42, 0.08, (-0.06, 0.05)).moved(0.05, 0.03, 0.07)), FLAMME_COEUR)
    sparks = [pieces.icosphere(g.uniform(0.008, 0.016), 0)
              .moved(g.uniform(-0.2, 0.2), g.uniform(0.8, 1.5), g.uniform(-0.2, 0.2)) for _ in range(9)]
    flames.add(merge(*sparks), FLAMME_COEUR)

    out = m.child("eteint")
    fallen = []
    for k in range(5):
        a = k * TAU / 5 + g.uniform(-0.3, 0.3)
        foot = np.array((0.46 * math.cos(a), 0.07, 0.46 * math.sin(a)))
        tip = np.array((-0.12 * math.cos(a + 0.5), g.uniform(0.07, 0.17), -0.12 * math.sin(a + 0.5)))
        fallen.append(pieces.sweep([foot, (foot + tip) / 2, tip], (0.072, 0.06, 0.028), sides=7))
    fallen = merge(*fallen).painted(
        lambda c, n: (1, 1, 1) if math.hypot(c[0], c[2]) > 0.3 else (0.34, 0.33, 0.33))
    out.add(fallen.shaded(g, 0.18), BUCHE)
    lumps = [pieces.rock((0.1, 0.05, 0.09), g, points=8).moved(r * math.cos(a), 0.01, r * math.sin(a))
             for r, a in zip(g.uniform(0.0, 0.33, 12), g.uniform(0, TAU, 12))]
    out.add(merge(*lumps).shaded(g, 0.3), CHARBON)
    heap = [pieces.blob(1.0, g, subdivisions=1, lumpiness=0.25).at(T.translate(x, 0.02, z), T.scale(r, 0.045, r))
            for x, z, r in ((0.0, 0.0, 0.2), (0.17, -0.12, 0.12), (-0.14, 0.13, 0.13))]
    out.add(merge(*heap).shaded(g, 0.2), Material("cendre_claire", 0x8C857D, roughness=1.0))
    # A flat stone set on the ring, in front: fish and shellfish are laid on it to cook. Its own
    # generator, so that the rest of the fire stays as it was.
    own = np.random.default_rng(5)
    slab = pieces.rock((0.54, 0.075, 0.3), own, points=26, flat=0.3, sink=0.0)
    low, high = slab.bounds()
    slab = slab.moved(-(low[0] + high[0]) / 2, -low[1], -(low[2] + high[2]) / 2)
    top = COOKING_STONE
    slab = slab.displaced(lambda p: np.where(p[:, 1:2] > (high[1] - low[1]) * 0.62, p * (1, 0, 1) + (0, (high[1] - low[1]) * 0.8, 0), p))
    lo, hi = slab.bounds()
    m.add(slab.moved(0, top - hi[1], 0.6).painted((1.12, 1.1, 1.06)).shaded(own, 0.1), PIERRE)
    for number, x in enumerate((-0.12, 0.13), 1):
        m.socket(f"cuisson_{number}", T.translate(x, top, 0.6))
    m.socket("feu", T.translate(0, 0.35, 0))
    return m


def laid_palm(gen, length: float, width: float, pairs: int) -> Mesh:
    """A palm leaf lying flat along +x: long leaflets swept towards its tip, one over the next."""
    t = np.linspace(0.0, 1.0, pairs + 1)
    spine = np.stack((length * t, -0.04 * t * t, np.zeros_like(t)), axis=1)
    pts, faces = [tuple(q) for q in spine], []
    for i in range(pairs):
        w = width * (0.45 + 0.55 * math.sin(math.pi * min(1.0, 0.2 + t[i] * 0.8))) * gen.uniform(0.8, 1.15)
        for side in (-1, 1):
            pts.append(tuple(spine[i] + (w * gen.uniform(1.15, 1.5), -0.035, side * w * gen.uniform(0.5, 0.75))))
            faces.append((i, i + 1, len(pts) - 1) if side < 0 else (i + 1, i, len(pts) - 1))
    stem = pieces.sweep(spine, np.linspace(0.02, 0.006, len(spine)), sides=3, caps=False)
    m = merge(Mesh(np.array(pts), faces, closed=False), stem)
    m.closed = False
    return m


@kit.model("abri_palmes", lods=2, tags=TAGS + ("camp", "batiment"))
def abri_palmes(v):
    """The first shelter: a lean-to of palm fronds on a frame of branches, open to the front (+z)."""
    g = v.gen
    m = Model("abri_palmes")
    W, H, Dp = 2.8, 1.9, 2.2
    frame = []
    for x in (-W / 2, W / 2):
        frame.append(pieces.beam((x, 0, Dp / 2 - 0.1), (x + g.uniform(-0.05, 0.05), H, Dp / 2 - 0.1), 0.1, sides=6))
        frame.append(pieces.beam((x, H - 0.25, Dp / 2 - 0.1), (x + 0.1, H + 0.12, Dp / 2 + 0.05), 0.06, sides=5))  # fork
        frame.append(pieces.beam((x, H - 0.02, Dp / 2 - 0.05), (x, 0.0, -Dp / 2), 0.08, sides=5))                  # rafter
    frame.append(pieces.beam((-W / 2 - 0.3, H, Dp / 2 - 0.08), (W / 2 + 0.3, H, Dp / 2 - 0.08), 0.1, sides=6))        # ridge
    frame.append(pieces.beam((-W / 2 - 0.2, H * 0.5, 0.0), (W / 2 + 0.2, H * 0.5, 0.0), 0.06, sides=5))
    m.add(merge(*frame).shaded(g, 0.15), POTEAU)
    slope = math.atan2(H, Dp)
    run, rise = Dp - 0.08, H + 0.02
    thatch = pieces.thatch(W + 0.55, run, rise, rows=v.detail(5, 3), bundle=v.detail(0.25, 0.55), thickness=0.09,
                           straws=v.detail(70, 0), stems=v.detail(2, 0), gen=g)
    m.add(thatch.shaded(g, 0.12), CHAUME_PALME, T.translate(0, 0.1, Dp / 2 + 0.02), T.rotate_y(math.pi))
    fronds, fringe = [], []
    length = math.hypot(run, rise)
    for k in range(v.detail(6, 3)):                 # fresh palms laid over the thatch, from the ridge down
        x = -W / 2 + (k + 0.5) * W / v.detail(6, 3) + g.uniform(-0.12, 0.12)
        f = laid_palm(g, length * g.uniform(0.62, 0.9), 0.46, v.detail(12, 6))
        fronds.append(f.at(T.translate(x, H + 0.34 + 0.012 * (k % 3), Dp / 2 + 0.04), T.rotate_y(math.pi / 2),
                           T.rotate_z(-slope), T.rotate_y(g.uniform(-0.22, 0.22))).shaded(g, 0.26))
    for k in range(v.detail(9, 4)):                 # and their ends hanging before the ridge
        x = -W / 2 + (k + 0.5) * W / v.detail(9, 4)
        f = pieces.frond(g.uniform(0.24, 0.36), 0.15, droop=0.12, segments=v.detail(6, 3), gen=g, rise=0.0, fold=0.1,
                         rachis=0.008)
        fringe.append(f.at(T.translate(x, H + 0.13, Dp / 2 - 0.08), T.rotate_y(-math.pi / 2 + g.uniform(-0.5, 0.5)),
                           T.rotate_z(g.uniform(-1.25, -0.9))).shaded(g, 0.2))
    m.add(merge(*fronds), PALME_SECHE if v.index else PALME)
    m.add(merge(*fringe), PALME_SECHE)
    pad = pieces.box(2.0, 0.07, 0.8, bevel=0.03).moved(0, 0.0, -0.62)
    m.add(pad.shaded(g, 0.2), CHAUME)
    bed = [pieces.frond(g.uniform(0.8, 1.1), 0.3, droop=0.03, segments=v.detail(9, 4), gen=g, rise=0.02, fold=0.04).at(
        T.translate(g.uniform(-0.75, 0.2), 0.085 + 0.004 * k, -0.62 + g.uniform(-0.28, 0.28)),
        T.rotate_y(g.uniform(-0.35, 0.35))) for k in range(v.detail(9, 4))]
    m.add(merge(*bed).shaded(g, 0.2), PALME_SECHE)
    return m.rest()


# ---------------------------------------------------------------------- the hut, in three stages
HUT_W, HUT_D, HUT_H, FLOOR = 4.2, 3.4, 2.3, 0.7
UNDER = 0.55                        # how far it goes down under y = 0, for a beach that falls away under one side of it
STEPS, STEP_DOWN, STEP_OUT = 5, 0.23, 0.28      # the last two are under the sand where it is flat


def hut_base(m, g, floor_part: float):
    """Stilts on stone footings, beams, and a part of the floor (0 to 1)."""
    posts, stones = [], []
    for x in (-HUT_W / 2 + 0.15, 0.0, HUT_W / 2 - 0.15):
        for z in (-HUT_D / 2 + 0.15, HUT_D / 2 - 0.15):
            posts.append(pieces.beam((x, 0.0, z), (x, FLOOR, z), 0.18).shaded(g, 0.12))
            stones.append(pieces.rock((0.44, UNDER + 0.12, 0.42), g, points=16, flat=0.4).moved(x, -UNDER, z).shaded(g, 0.2))
    m.add(merge(*posts), POTEAU)
    m.add(merge(*stones), PIERRE)
    beams = [pieces.beam((-HUT_W / 2, FLOOR - 0.08, z), (HUT_W / 2, FLOOR - 0.08, z), 0.16, up=(0, 0, 1)).shaded(g, 0.1)
             for z in (-HUT_D / 2 + 0.15, HUT_D / 2 - 0.15)]
    beams += [pieces.beam((x, FLOOR - 0.06, -HUT_D / 2), (x, FLOOR - 0.06, HUT_D / 2 + 0.9), 0.12).shaded(g, 0.1)
              for x in (-HUT_W / 2 + 0.15, -0.7, 0.7, HUT_W / 2 - 0.15)]
    m.add(merge(*beams), PLANCHE_SOMBRE)
    n = int(round((HUT_D + 0.9) / 0.24 * floor_part))
    boards = []
    for k in range(n):
        z = -HUT_D / 2 + 0.12 + k * 0.24
        p = pieces.plank(HUT_W + 0.1, 0.23, 0.05, g, wobble=0.02)
        k_ = (1.0, 0.9, 0.95)[int(g.integers(0, 3))]
        boards.append(p.moved(g.uniform(-0.03, 0.03), FLOOR, z).painted((k_, k_, k_)).shaded(g, 0.06))
    m.add(merge(*boards), PLANCHE)

OPEN = math.radians(14)     # what the open door keeps from the wall


def hut_steps(m, g):
    """The way up, before the door."""
    out = HUT_D / 2 + 1.0
    steps = [pieces.box(1.0, 0.06, 0.3, bevel=0.01).moved(0, FLOOR - (k + 1) * STEP_DOWN, out + k * STEP_OUT).shaded(g, 0.1)
             for k in range(STEPS)]
    lean = STEP_OUT / STEP_DOWN         # the sides go through the middle of the steps
    top, foot = out - STEP_DOWN * lean, out + (FLOOR + UNDER - STEP_DOWN) * lean
    steps += [pieces.beam((sx * 0.5, -UNDER, foot), (sx * 0.5, FLOOR, top), 0.08) for sx in (-1, 1)]
    m.add(merge(*steps), PLANCHE)


def hut_frame(m, g, roof_frame: bool):
    """Corner posts, studs, top plates and, when roof_frame, the rafters of the gable roof."""
    top = FLOOR + HUT_H
    parts = []
    for x in (-HUT_W / 2 + 0.1, -0.7, 0.7, HUT_W / 2 - 0.1):
        for z in (-HUT_D / 2 + 0.1, HUT_D / 2 - 0.1):
            parts.append(pieces.beam((x, FLOOR, z), (x, top, z), 0.12))
    for z in (-HUT_D / 2 + 0.1, HUT_D / 2 - 0.1):
        parts.append(pieces.beam((-HUT_W / 2, top, z), (HUT_W / 2, top, z), 0.13, up=(0, 0, 1)))
    for x in (-HUT_W / 2 + 0.1, HUT_W / 2 - 0.1):
        parts.append(pieces.beam((x, top, -HUT_D / 2), (x, top, HUT_D / 2), 0.13))
    if roof_frame:
        rh = 1.3
        for x in np.linspace(-HUT_W / 2 - 0.2, HUT_W / 2 + 0.2, 5):
            for side in (-1, 1):
                parts.append(pieces.beam((x, top - 0.08, side * (HUT_D / 2 + 0.35)), (x, top + rh + 0.05, 0), 0.09, sides=6))
        parts.append(pieces.beam((-HUT_W / 2 - 0.4, top + rh, 0), (HUT_W / 2 + 0.4, top + rh, 0), 0.12, sides=6))
    m.add(merge(*parts).shaded(g, 0.12), POTEAU)


@kit.model("cabane", variants=3, lods=2, ground=UNDER + 0.05, tags=TAGS + ("batiment", "chantier"))
def cabane(v):
    """The hut the player keeps until the end, in three building stages: a (footings, beams, half
    the floor, planks waiting), b (floor, frame, roof frame, the back wall), c (finished: plank
    walls, thatched gable roof, door left open, window with its shutter, porch). Steps go up to all
    three. It stands on a slope too: its stones and its steps go on under y = 0."""
    g = v.gen
    stage = v.index
    m = Model("cabane")
    hut_base(m, g, 0.45 if stage == 0 else 1.0)
    top = FLOOR + HUT_H
    if stage == 0:
        for k in range(6):
            p = pieces.plank(2.4, 0.24, 0.05, g, wobble=0.04).shaded(g, 0.1)
            m.add(p, PLANCHE_CLAIRE, T.translate(0.4, FLOOR + 0.05 * (k // 2 + 1), -1.2 + (k % 2) * 0.26),
                  T.rotate_y(g.uniform(-0.08, 0.08)))
        m.add(merge(*[pieces.torus(0.22 - k * 0.012, 0.025, 12, 4).moved(0, 0.025 + k * 0.045, 0) for k in range(4)]),
              CORDE, T.translate(-1.4, FLOOR + 0.04, -0.95))
        hut_steps(m, g)
        return m
    hut_frame(m, g, roof_frame=stage == 1)
    door = (-0.5, 0.45, 0.0, 1.9)
    window = (0.75, 1.55, 0.9, 1.6)
    back = plank_wall(g, HUT_W - 0.1, HUT_H, openings=())
    m.add(back, PLANCHE, T.translate(0, FLOOR, -HUT_D / 2 + 0.06), T.rotate_y(math.pi))
    if stage == 1:
        low = HUT_H * 0.45        # the front wall begins, on each side of the way in
        m.add(plank_wall(g, HUT_W - 0.1, low, openings=((*door[:3], low),)), PLANCHE, T.translate(0, FLOOR, HUT_D / 2 - 0.06))
        hut_steps(m, g)
        return m
    m.add(plank_wall(g, HUT_W - 0.1, HUT_H, openings=(door, window)), PLANCHE, T.translate(0, FLOOR, HUT_D / 2 - 0.06))
    for side in (-1, 1):
        wall = plank_wall(g, HUT_D - 0.1, HUT_H, openings=((-0.4, 0.4, 0.95, 1.55),) if side > 0 else ())
        m.add(wall, PLANCHE, T.translate(side * (HUT_W / 2 - 0.06), FLOOR, 0), T.rotate_y(side * math.pi / 2))
        gable = pieces.section([(-HUT_D / 2, 0.0), (HUT_D / 2, 0.0), (0.0, 1.3)], 0.08)
        m.add(gable.shaded(g, 0.1), PLANCHE_SOMBRE, T.translate(side * (HUT_W / 2 - 0.06), top, 0))
    thatch, poles, ties = thatch_roof(g, HUT_W, HUT_D, 1.3, overhang=0.45, rows=v.detail(5, 3),
                                      bundle=v.detail(0.17, 0.46), straws=v.detail(90, 0), stems=v.detail(4, 0))
    m.add(thatch, CHAUME_TOIT, T.translate(0, top, 0))
    m.add(poles.shaded(g, 0.1), POTEAU, T.translate(0, top, 0))
    m.add(ties, CORDE, T.translate(0, top, 0))
    # Door, window frame and shutter, porch rail.
    zf = HUT_D / 2 - 0.02
    leaf = merge(*[pieces.box(0.19, 1.88, 0.05, bevel=0.01).moved(-0.4 + k * 0.2, 0, 0).shaded(g, 0.1) for k in range(5)])
    # It stays open, folded back along the wall on the side without a window: one walks in.
    hinge = (T.translate(door[0] - 0.06, FLOOR + 0.02, zf + 0.09), T.rotate_y(math.pi + OPEN), T.translate(0.5, 0, 0))
    m.add(leaf, PLANCHE_SOMBRE, *hinge)
    battens = [pieces.box(0.9, 0.12, 0.03).moved(0, y, side * 0.04).shaded(g, 0.1) for y in (0.35, 1.45) for side in (-1, 1)]
    m.add(merge(*battens), PLANCHE_SOMBRE, *hinge)
    m.add(merge(*[pieces.box(0.05, 0.14, 0.05).moved(0.36, 0.95, side * 0.05) for side in (-1, 1)]), FER, *hinge)
    m.add(merge(*[pieces.beam((x, FLOOR, zf + 0.03), (x, FLOOR + door[3] + 0.04, zf + 0.03), 0.07) for x in (door[0] - 0.02, door[1] + 0.02)],
                pieces.beam((door[0] - 0.08, FLOOR + door[3] + 0.04, zf + 0.03), (door[1] + 0.08, FLOOR + door[3] + 0.04, zf + 0.03), 0.08)),
          PLANCHE_SOMBRE)
    frame = [pieces.beam((window[0] - 0.05, FLOOR + window[2] + dy, zf + 0.03), (window[1] + 0.05, FLOOR + window[2] + dy, zf + 0.03), 0.08)
             for dy in (-0.04, window[3] - window[2] + 0.04)]
    frame += [pieces.beam((x, FLOOR + window[2] - 0.08, zf + 0.03), (x, FLOOR + window[3] + 0.08, zf + 0.03), 0.07)
              for x in (window[0] - 0.04, window[1] + 0.04)]
    m.add(merge(*frame), PLANCHE_SOMBRE)
    shutter = merge(*[pieces.box(0.2, 0.72, 0.04).moved(k * 0.205, 0, 0) for k in range(4)]).shaded(g, 0.1)
    m.add(shutter, PLANCHE_CLAIRE, T.translate(window[1] + 0.12, FLOOR + window[2] - 0.02, zf + 0.12), T.rotate_y(-1.2),
          T.translate(0.1, 0, 0))
    for x in (-HUT_W / 2 + 0.15, -0.7, 0.7, HUT_W / 2 - 0.15):
        if x > -0.6 and x < 0.6:
            continue
        m.add(pieces.beam((x, FLOOR, HUT_D / 2 + 0.85), (x, FLOOR + 0.9, HUT_D / 2 + 0.85), 0.08, sides=6), POTEAU)
    for x0, x1 in ((-HUT_W / 2 + 0.15, -0.7), (0.7, HUT_W / 2 - 0.15)):
        m.add(pieces.beam((x0, FLOOR + 0.85, HUT_D / 2 + 0.85), (x1, FLOOR + 0.85, HUT_D / 2 + 0.85), 0.07, sides=6), POTEAU)
    hut_steps(m, g)
    m.socket("porte", T.translate(0, FLOOR, HUT_D / 2 + 0.1))
    m.socket("lanterne", T.translate(-0.9, FLOOR + 2.1, HUT_D / 2 + 0.6))
    return m


# ---------------------------------------------------------------------- boats and tools
# The planks stove in by the sea: (side, plank from the keel) -> what is left of its length.
HOLES = {(1, 1): ((-0.5, -0.2), (0.2, 0.5)), (1, 2): ((-0.5, -0.25), (0.17, 0.5)), (1, 3): ((-0.5, -0.04),),
         (1, 4): ((-0.5, -0.3), (0.31, 0.5)), (-1, 2): ((-0.5, 0.06), (0.3, 0.5)), (-1, 4): ((-0.5, -0.12),)}


def patches(kept):
    """What is missing between the pieces left of a plank."""
    edges = [-0.5] + [x for piece in kept for x in piece] + [0.5]
    return [(a, b) for a, b in zip(edges[::2], edges[1::2]) if b - a > 1e-6]


# Wood just split, pale against the old hull: what was mended must read from the beach.
BOIS_NEUF = Material("bois_neuf", 0xD6AC70, roughness=0.75, tint=True)


def rowboat(v, name: str, stage: int, mended: tuple = ()) -> Model:
    """The rowboat stove in (stage 0), planked again (1) or fitted out (2): the same hull and origin.
    A stove in hull may have some of its holes mended already (keys of HOLES)."""
    g = v.gen
    L, B, D = 3.9, 1.5, 0.62
    shape = dict(bow=1.9, stern=0.42, sheer=0.34, bottom=2.0)
    half_beam, gunwale = pieces.hull_shape(L, B, D, **shape)

    def on_hull(x, s, inset):
        """The point at section position s, inset inwards from the outer skin, square to it."""
        b, h, u = max(half_beam(x), 0.04), gunwale(x), abs(s)
        slope = 2.0 * h * u
        norm = math.hypot(slope, b)
        return np.array((x, h * u * u + inset * b / norm, math.copysign(max(b * u - inset * slope / norm, 0.0), s)))

    def thwart(x, height):
        """The half width of a seat at this height: up to the inner face of the planking."""
        return half_beam(x) * math.sqrt(height / gunwale(x)) - 0.02

    edges = (0.0, 0.34, 0.55, 0.72, 0.86, 1.0)
    low, paint, fresh = [], [], []
    for side in (-1, 1):
        for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
            s0, s1 = (a, b) if side > 0 else (-b, -a)
            kept = HOLES.get((side, k), ((-0.5, 0.5),)) if stage < 2 else ((-0.5, 0.5),)
            k_ = (1.0, 0.86, 1.06, 0.92, 1.0)[k] * (0.82 if stage == 0 else 1.0)
            for start, end in kept:
                broken = dict(splinter=0.07, gen=g) if stage == 0 and end - start < 0.99 and (side, k) not in mended else {}
                plank = pieces.strake(L, B, D, s0, s1, start, end, thickness=0.032, stations=v.detail(14, 8), lap=0.022,
                                      **broken, **shape)
                (paint if k == 4 else low).append(plank.painted((k_, k_, k_)).shaded(g, 0.05))
            if (stage == 1 or (side, k) in mended) and (side, k) in HOLES:
                for start, end in patches(kept):
                    plank = pieces.strake(L, B, D, s0, s1, start, end, thickness=0.033, stations=v.detail(8, 4), lap=0.024, **shape)
                    fresh.append(plank.shaded(g, 0.08))
    m = Model(name)
    bow = T.rotate_y(-math.pi / 2)
    m.add(merge(*low), PLANCHE, bow)
    m.add(merge(*paint), Material("bande_peinte", 0x3E7E84, roughness=0.65, tint=True), bow)
    if fresh:
        m.add(merge(*fresh), BOIS_NEUF, bow)
    # The flat stern, the keel and the stem.
    stern = [(half_beam(-L / 2) * u, gunwale(-L / 2) * abs(u) ** 2.0) for u in np.linspace(-1, 1, 11)]
    m.add(pieces.section(stern, 0.05).shaded(g, 0.08), PLANCHE_CLAIRE, bow, T.translate(-L / 2 + 0.03, 0, 0))
    stem = [(L * 0.3, 0.0, 0.0), (L * 0.42, 0.05, 0.0), (L * 0.49, 0.36, 0.0), (L * 0.515, gunwale(L / 2) + 0.14, 0.0)]
    m.add(merge(pieces.beam((-L / 2 - 0.01, 0.0, 0), (L * 0.31, 0.0, 0), 0.075),
                pieces.sweep(pieces.curve(stem, 4), 0.045, sides=4, start=0.125)).shaded(g, 0.1), PLANCHE_SOMBRE, bow)
    # Ribs and floor boards.
    ribs = []
    for x in np.linspace(-L * 0.4, L * 0.33, v.detail(7, 4)):
        for side in (-1, 1):
            reach = 0.52 if stage == 0 and len(mended) < 4 and side > 0 and -0.1 < x < 0.5 else 0.95     # a broken rib
            ribs.append(pieces.sweep([on_hull(x, side * u, 0.042) for u in np.linspace(0.0, reach, v.detail(9, 5))], 0.022,
                                     sides=4, start=0.125))
    m.add(merge(*ribs).shaded(g, 0.1), MEMBRURE, bow)
    boards = [pieces.plank(L * (0.64 - 0.05 * abs(z)), 0.15, 0.022, g, wobble=0.02)
              .moved(-0.12, 0.115 + 0.018 * abs(z), z * 0.165).shaded(g, 0.1) for z in (-1, 0, 1)]
    if stage > 0 or len(mended) >= 4:
        m.add(merge(*boards), PLANCHE_CLAIRE, bow)
    else:
        loose = pieces.plank(1.5, 0.17, 0.03, g, wobble=0.05).shaded(g, 0.12)
        m.add(loose, PLANCHE, bow, T.translate(-0.15, 0.12, -0.08), T.rotate_y(0.22), T.rotate_z(0.02), T.rotate_x(-0.12))
    # Thwarts, the stern seat and the breast hook.
    seats = []
    for x, w in ((-0.62, 0.26), (0.28, 0.27), (1.05, 0.2)) if stage == 2 else ():
        b = thwart(x, gunwale(x) * 0.66)
        seats.append(pieces.box(w, 0.045, 2 * b, bevel=0.012).moved(x, gunwale(x) * 0.66, 0).shaded(g, 0.09))
    b = thwart(-L * 0.45, gunwale(-L / 2) * 0.66)
    if stage == 2:
        seats.append(pieces.box(0.34, 0.04, 2 * b, bevel=0.01).moved(-L * 0.45, gunwale(-L / 2) * 0.66, 0).shaded(g, 0.09))
    seats.append(pieces.extrude([(L * 0.37, -half_beam(L * 0.37) + 0.02), (L * 0.49, 0.0),
                                 (L * 0.37, half_beam(L * 0.37) - 0.02)], 0.04).moved(0, gunwale(L * 0.43) - 0.06, 0))
    m.add(merge(*seats), PLANCHE_CLAIRE, bow)
    # Gunwales, and the two rowlocks.
    rails = []
    for side in (-1, 1):
        spans = ((-0.5, -0.16), (0.27, 0.5)) if stage == 0 and side > 0 else ((-0.5, 0.5),)
        for start, end in spans:
            xs = np.linspace(L * start, L * end, v.detail(18, 9))
            rails.append(pieces.sweep([(x, gunwale(x) + 0.012, side * max(half_beam(x) - 0.012, 0.0)) for x in xs], 0.042,
                                      sides=v.sides(6)))
    rails.append(pieces.beam((-L / 2, gunwale(-L / 2) + 0.012, -half_beam(-L / 2)),
                             (-L / 2, gunwale(-L / 2) + 0.012, half_beam(-L / 2)), 0.075))
    m.add(merge(*rails).shaded(g, 0.08), PLANCHE_CLAIRE if stage == 2 else PLANCHE, bow)
    if stage < 2:
        return m.rest()
    locks = []
    for side in (-1, 1):
        z = side * (half_beam(-0.14) - 0.012)
        locks += [pieces.beam((-0.14 + d, gunwale(-0.14), z), (-0.14 + d, gunwale(-0.14) + 0.12, z), 0.028, sides=5)
                  for d in (-0.055, 0.055)]
    m.add(merge(*locks), FER, bow)
    oars, blades = [], []
    for side in (-1, 1):
        a = np.array((0.95, gunwale(1.05) * 0.66 + 0.085, side * 0.2))
        b = np.array((-1.5, gunwale(-0.62) * 0.66 + 0.075, side * 0.34))
        oars.append(pieces.beam(a, b, 0.048, sides=7))
        oars.append(pieces.beam(a, a + (0.2, 0.006, -side * 0.0), 0.058, sides=7))
        way = (b - a) / np.linalg.norm(b - a)
        tip = b + way * 0.52
        across = np.array((-way[2], 0.0, way[0]))
        outline = [b + across * 0.025, b + way * 0.14 + across * 0.075, tip + across * 0.062, tip - across * 0.062,
                   b + way * 0.14 - across * 0.075, b - across * 0.025]
        blades.append(pieces.hull([p + (0, dy, 0) for p in outline for dy in (-0.011, 0.011)]))
    shipped = m.child("rames_rangees")        # hidden while the oars are out
    shipped.add(merge(*oars).shaded(g, 0.08), PLANCHE_CLAIRE, bow)
    shipped.add(merge(*blades).shaded(g, 0.08), PLANCHE_CLAIRE, bow)
    pail = pieces.lathe([(0.085, 0.0), (0.115, 0.19), (0.1, 0.19), (0.075, 0.03), (0.0, 0.03)], 10)
    m.add(pail.shaded(g, 0.1), PLANCHE_SOMBRE, bow, T.translate(-1.28, 0.13, 0.2))
    m.add(pieces.torus(0.11, 0.008, 10, 4).moved(0, 0.14, 0), FER, bow, T.translate(-1.28, 0.13, 0.2))
    coil = merge(*[pieces.torus(0.15 - k * 0.012, 0.016, 14, 4).moved(1.45, 0.15 + k * 0.026, 0) for k in range(3)])
    m.add(coil, CORDE, bow)
    # Who sits faces its socket's +z. In model space the bow is +z and starboard (dame_d) -x.
    for seat, z, yaw in (("rameur", 0.28, math.pi), ("rameur_avant", -0.62, 0.0), ("passager", 1.05, math.pi)):
        m.socket(seat, T.translate(0, gunwale(z) * 0.66 + 0.035, z), T.rotate_y(yaw))
    # The stern bench, behind a rower who faces the bow.
    m.socket("passager_arriere", T.translate(0, gunwale(-L / 2) * 0.66 + 0.02, -L * 0.45))
    pin = half_beam(-0.14) - 0.012
    m.socket("dame_g", T.translate(pin, gunwale(-0.14) + 0.075, -0.14))
    m.socket("dame_d", T.translate(-pin, gunwale(-0.14) + 0.075, -0.14), T.rotate_y(math.pi))
    return m.rest()


@kit.model("barque", lods=2, tags=TAGS + ("bateau",))
def barque(v):
    """The rowboat rebuilt from the wreck: overlapping planks with a faded painted strake, a flat
    stern, ribs and floor boards, three thwarts, rowlocks, two oars shipped across them, a bailing
    pail and a coil of line; bow at +z."""
    return rowboat(v, "barque", 2)


@kit.model("barque_a", lods=2, tags=TAGS + ("bateau", "chantier"))
def barque_a(v):
    """The rowboat as found, before the repair: hull stove in, ribs showing, planks missing. Same
    origin and footprint as barque."""
    return rowboat(v, "barque_a", 0)


# The planks go back in three loads: the bottom of the big hole, then the two widest gaps, then the rest
# (barque_b, which also closes the gunwale).
MENDED = ((1, 1), (1, 2), (1, 3), (-1, 4))


@kit.model("barque_tiers_1", lods=2, tags=TAGS + ("bateau", "chantier"))
def barque_tiers_1(v):
    """The stove in rowboat with a third of its planks back: pale new wood low on the worst side. Same
    origin and footprint as barque."""
    return rowboat(v, "barque_tiers_1", 0, MENDED[:2])


@kit.model("barque_tiers_2", lods=2, tags=TAGS + ("bateau", "chantier"))
def barque_tiers_2(v):
    """Two thirds of the planks back: the rib and the floor boards mended, the gunwale still open. Same
    origin and footprint as barque."""
    return rowboat(v, "barque_tiers_2", 0, MENDED)


@kit.model("barque_b", lods=2, tags=TAGS + ("bateau", "chantier"))
def barque_b(v):
    """The rowboat half repaired: planked again in new pale wood, floor boards in, no thwarts and no
    oars yet. Same origin and footprint as barque."""
    return rowboat(v, "barque_b", 1)


# ---------------------------------------------------------------------- fish
FISH = {
    # name: (length, height, width, profile, back, belly, extra)
    "sardine": (0.18, 0.04, 0.025, "slim", 0x3E6E8E, 0xE6ECEE, {}),
    "maquereau": (0.34, 0.07, 0.05, "slim", 0x2F6E62, 0xE4E8E2, {"stripes": 9}),
    "bar": (0.6, 0.15, 0.08, "classic", 0x6A7680, 0xE0E2DE, {"dorsal": (0.3, 0.62, 0.32)}),
    "dorade": (0.4, 0.17, 0.06, "deep", 0x8A9098, 0xEEE6D2, {"dorsal": (0.25, 0.7, 0.25)}),
    "thon": (1.4, 0.34, 0.24, "torpedo", 0x22385A, 0xD8DDE0, {"tail": 0.45, "fork": 1.0, "dorsal": (0.45, 0.6, 0.35)}),
    "barracuda": (1.1, 0.13, 0.09, "slim", 0x5A6A70, 0xD8DAD4, {"stripes": 14, "dorsal": (0.55, 0.65, 0.4)}),
    "merou": (0.9, 0.3, 0.2, "bulky", 0x6A5440, 0xB8A488, {"tail": 0.3, "fork": 0.0, "dorsal": (0.25, 0.75, 0.18)}),
    "perroquet": (0.5, 0.18, 0.1, "classic", 0x2FB0A0, 0xE890A8, {"fork": 0.2, "dorsal": (0.25, 0.72, 0.15)}),
    "poisson_globe": (0.3, 0.2, 0.2, "round", 0x8A8A5A, 0xF0EAD8, {"fork": 0.0, "dorsal": (0.7, 0.8, 0.3)}),
    "rouget": (0.3, 0.08, 0.05, "classic", 0xC8483C, 0xF0C8B4, {"dorsal": (0.35, 0.55, 0.4)}),
}
PROFILES = {
    "slim": lambda u: (0.15 + 0.85 * math.sin(math.pi * min(1, u * 1.15)) ** 0.7, 0.2 + 0.8 * math.sin(math.pi * min(1, u * 1.1)) ** 0.8),
    "classic": lambda u: (0.15 + 0.85 * math.sin(math.pi * min(1, u * 1.05)) ** 0.6, 0.2 + 0.8 * math.sin(math.pi * u) ** 0.7),
    "deep": lambda u: (0.12 + 0.88 * math.sin(math.pi * min(1, u)) ** 0.45, 0.2 + 0.8 * math.sin(math.pi * u) ** 0.8),
    "torpedo": lambda u: (0.1 + 0.9 * math.sin(math.pi * min(1, u * 1.08)) ** 0.9, 0.1 + 0.9 * math.sin(math.pi * min(1, u * 1.08)) ** 0.9),
    "bulky": lambda u: (0.2 + 0.8 * math.sin(math.pi * min(1, u * 0.95 + 0.05)) ** 0.4, 0.3 + 0.7 * math.sin(math.pi * u) ** 0.5),
    "round": lambda u: (0.08 + 0.92 * math.sin(math.pi * u) ** 0.35, 0.08 + 0.92 * math.sin(math.pi * u) ** 0.35),
}


def _fish_builder(name):
    length, height, width, profile, back, belly, extra = FISH[name]

    def build(v):
        m = fish(v.gen, length, height, width, PROFILES[profile], (lin(back), lin(belly)), **extra)
        m.root.name = name
        return m
    build.__doc__ = f"A {name.replace('_', ' ')}, {length:.2f} m, head towards +z."
    return build


for _name in FISH:
    kit.model(_name, tags=TAGS + ("poisson",))(_fish_builder(_name))


# ---------------------------------------------------------------------- felling a palm
CUT_WOOD = Material("bois_coupe", 0xDDBB84, roughness=0.85)
CUT_DARK = Material("bois_coupe_coeur", 0x9C7442, roughness=0.9)


def cut_face(radius: float, sides: int) -> list:
    """The fresh end of a sawn log, facing up at y = 0: pale wood with its rings and heart."""
    return [(pieces.cylinder(radius, 0.012, sides), CUT_WOOD),
            (merge(pieces.torus(radius * 0.6, 0.006, sides, 4), pieces.torus(radius * 0.3, 0.006, sides, 4)).moved(0, 0.012, 0), CUT_DARK),
            (pieces.cylinder(radius * 0.09, 0.016, 6), CUT_DARK)]


@kit.model("palmier_souche", lods=2, tags=TAGS + ("plante",))
def palmier_souche(v):
    """What is left of a felled palm: its flared foot, as wide as palmier_a's, the pale cut, chips."""
    g = v.gen
    sides = v.sides(8)
    foot = pieces.lathe([(0.34, 0.0), (0.29, 0.14), (0.265, 0.26), (0.255, 0.4), (0.245, 0.42)], sides)
    foot = foot.painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.11) % 2 == 0 else (0.78,) * 3).shaded(g, 0.1)
    m = Model("palmier_souche").add(foot, STIPE)
    for mesh, mat in cut_face(0.235, sides):
        m.add(mesh, mat, T.translate(0, 0.42, 0))
    m.add(pieces.hull([(0.05, 0.43, -0.22), (-0.09, 0.43, -0.2), (-0.02, 0.56, -0.23), (-0.02, 0.43, -0.16)]), CUT_WOOD)
    for _ in range(v.detail(9, 4)):
        a, d = g.uniform(0, TAU), g.uniform(0.4, 0.75)
        chip = pieces.box(g.uniform(0.06, 0.12), 0.022, g.uniform(0.03, 0.055), bevel=0.006)
        m.add(chip.shaded(g, 0.15), CUT_WOOD, T.translate(d * math.cos(a), 0, d * math.sin(a)), T.rotate_y(g.uniform(0, TAU)))
    return m


@kit.model("palmier_tronc_couche", lods=2, ground=0.05, tags=TAGS + ("plante",))
def palmier_tronc_couche(v):
    """The felled trunk lying along x, its cut foot towards -x, the crushed crown at the far end."""
    g = v.gen
    length, r0, r1 = 7.2, 0.25, 0.14
    n = v.detail(24, 10)
    t = np.linspace(0, 1, n + 1)
    radii = (r0 + (r1 - r0) * t) * np.where(np.arange(n + 1) % 2 == 0, 1.05, 0.95)
    path = np.stack((-length / 2 + length * t, radii * 0.95, 0.22 * np.sin(t * math.pi)), axis=1)
    trunk = pieces.sweep(path, radii, sides=v.sides(8))
    trunk = trunk.painted(lambda c, n_: (1, 1, 1) if int((c[0] + 10) / (length / n)) % 2 == 0 else (0.78,) * 3).shaded(g, 0.08)
    trunk = trunk.displaced(lambda p: np.where(p[:, 1:2] < 0, p * (1, 0, 1), p))
    m = Model("palmier_tronc_couche").add(trunk, STIPE)
    for mesh, mat in cut_face(r0 * 0.97, v.sides(8)):
        m.add(mesh, mat, T.translate(-length / 2 - 0.004, r0 * 0.99, path[0][2]), T.rotate_z(math.pi / 2))
    tip = path[-1]
    for k in range(v.detail(7, 4)):
        L = g.uniform(1.4, 2.2)
        frond = pieces.frond(L, L * 0.3, droop=0.12, segments=v.detail(8, 4), gen=g, rise=0.1, fold=0.2, rachis=0.03)
        frond = frond.at(T.translate(tip[0] - 0.1, 0.16 + 0.02 * k, tip[2]), T.rotate_y(-1.1 + k * 0.37 + g.uniform(-0.1, 0.1)),
                         T.rotate_z(g.uniform(-0.06, 0.04)))
        frond = frond.displaced(lambda p: np.maximum(p, (-99, 0.01, -99)))
        m.add(frond.shaded(g, 0.15), PALME if k % 3 else PALME_SECHE)
    return m


def clip_face(points: list, keep) -> list:
    """The part of a polygon where keep(p) >= 0, keep being linear over it (Sutherland-Hodgman)."""
    out = []
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        ka, kb = keep(a), keep(b)
        if ka >= 0:
            out.append(a)
        if (ka > 0 > kb) or (ka < 0 < kb):
            out.append(a + (b - a) * (ka / (ka - kb)))
    return out


def loop_of(edges: list) -> list:
    """The points of the closed outline made by directed edges; the last edge may be missing."""
    key = lambda p: tuple(np.round(p, 6))
    follow = {key(a): (a, b) for a, b in edges}
    ends = {key(b) for _, b in edges}
    at = next((k for k in follow if k not in ends), next(iter(follow)))
    points = []
    while at in follow:
        a, b = follow.pop(at)
        points.append(a)
        at = key(b)
        if at not in follow and (not points or at != key(points[0])):
            points.append(b)
    return points


def notched(trunk: Mesh, height: float, half: float, depth: float) -> tuple:
    """The trunk with a V cut out of its +z side: the edge of the V at height, depth times the radius
    into the wood, its mouth 2 * half high. Returns (the trunk left, the two faces of the cut)."""
    colors = trunk.face_colors()
    corners = [[trunk.vertices[i] for i in f] for f in trunk.faces]
    across = [a + (b - a) * ((height - a[1]) / (b[1] - a[1])) for c in corners for a, b in zip(c, c[1:] + c[:1])
              if (a[1] - height) * (b[1] - height) < 0]
    front, back = max(p[2] for p in across), min(p[2] for p in across)
    radius = (front - back) / 2
    edge = front - radius * depth
    slope = radius * depth / half
    verts, faces, tints, outlines = [], [], [], {1: [], -1: []}

    def add(points, tint) -> None:
        faces.append(tuple(range(len(verts), len(verts) + len(points))))
        verts.extend(points)
        tints.append(tint)

    for points, tint in zip(corners, colors):
        ys = [p[1] for p in points]
        crosses = min(ys) < height - 1e-9 and max(ys) > height + 1e-9
        bitten = any(p[2] > edge + slope * abs(p[1] - height) for p in points)
        if not crosses and not bitten:
            add(points, tint)
            continue
        for side in (1, -1):      # above the edge of the V, then below it
            part = clip_face(points, lambda p: side * (p[1] - height))
            if len(part) < 3 or max(side * (p[1] - height) for p in part) < 1e-9:
                continue
            keep = lambda p: edge + side * slope * (p[1] - height) - p[2]
            part = clip_face(part, keep)
            if len(part) < 3:
                continue
            add(part, tint)
            for a, b in zip(part, part[1:] + part[:1]):
                if abs(keep(a)) < 1e-9 and abs(keep(b)) < 1e-9 and np.linalg.norm(a - b) > 1e-6:
                    outlines[side].append((b, a))
    left = weld(Mesh(np.array(verts), faces, np.array(tints), closed=False))
    cuts = []
    for side, tone in ((1, 0.86), (-1, 1.0)):
        points = loop_of(outlines[side])
        cuts.append(Mesh(np.array(points), [tuple(range(len(points)))], np.full((1, 3), tone), closed=False))
    return left, cuts


def felling_palm(v, name: str, half: float, depth: float, chips: int) -> Model:
    """palmier_a with a notch 1.2 m up on +z, and the chips the blows have thrown at its foot."""
    m = kit.make(kit.entries["palmier"], 0, v.lod)
    m.root.name = name
    trunk, material = m.root.parts[0][0], m.root.parts[0][1]
    left, cuts = notched(trunk, 1.2, half, depth)
    solid = weld(merge(left, *cuts))
    solid.closed = trunk.closed
    m.root.parts[0] = (Mesh(solid.vertices, solid.faces[:len(left.faces)], solid.colors[:len(left.faces)]), material)
    m.add(Mesh(solid.vertices, solid.faces[len(left.faces):], solid.colors[len(left.faces):]), CUT_WOOD)
    g = v.gen
    for _ in range(v.detail(chips, chips // 2, 0)):
        d, a = g.uniform(0.45, 0.85), g.uniform(-1.3, 1.3)
        chip = pieces.box(g.uniform(0.06, 0.13), 0.022, g.uniform(0.03, 0.05), bevel=0.006)
        m.add(chip.shaded(g, 0.15), CUT_WOOD, T.translate(d * math.sin(a), 0, d * math.cos(a)), T.rotate_y(g.uniform(0, TAU)))
    return m


@kit.model("palmier_entaille_a", lods=3, tags=TAGS + ("plante",))
def palmier_entaille_a(v):
    """palmier_a after the first blows: a shallow V cut 1.2 m up on +z. Same origin and shape."""
    return felling_palm(v, "palmier_entaille_a", 0.11, 0.55, 5)


@kit.model("palmier_entaille_b", lods=3, tags=TAGS + ("plante",))
def palmier_entaille_b(v):
    """palmier_a about to fall: the V cut 1.2 m up on +z goes past the heart. Same origin and shape."""
    return felling_palm(v, "palmier_entaille_b", 0.22, 1.25, 12)


# The bark of logs one handles: lighter than a standing trunk's, so that no side of it goes black.
ECORCE_CLAIRE = Material("ecorce_claire", 0x8C6A4A, roughness=0.85)


@kit.model("buches", variants=2, lods=2, tags=TAGS + ("ressource",))
def buches(v):
    """Logs to pick up: a small stack (a) or a single split log (b), pale at their cut ends."""
    g = v.gen
    m = Model("buches")
    sides = v.sides(8)
    spots = ((-0.11, 0.09, 0.0), (0.11, 0.09, 0.02), (0.0, 0.27, -0.01)) if v.index == 0 else ((0.0, 0.09, 0.0),)
    for x, y, z in spots:
        L, r = g.uniform(0.62, 0.74), g.uniform(0.09, 0.105)
        turn = T.rotate_y(g.uniform(-0.09, 0.09))
        bark = pieces.cylinder(r, L, sides, caps=False).shaded(g, 0.2)
        lie = T.compose(T.translate(x, max(y, r), z), turn, T.rotate_x(math.pi / 2), T.translate(0, -L / 2, 0))
        m.add(bark, ECORCE_CLAIRE, lie)
        for end, way in ((-L / 2, -math.pi / 2), (L / 2, math.pi / 2)):
            face = T.compose(T.translate(x, max(y, r), z), turn, T.translate(0, 0, end), T.rotate_x(way))
            for mesh, mat in cut_face(r * 0.96, sides):
                m.add(mesh, mat, face)
    return m.rest()


@kit.model("barque_epave_planche", lods=2, tags=TAGS + ("epave", "ressource"))
def barque_epave_planche(v):
    """A single plank to tear off the wreck: weathered, its broken end splintered, two rusty nails."""
    g = v.gen
    m = Model("barque_epave_planche")
    board = pieces.plank(1.7, 0.24, 0.05, g, wobble=0.05).shaded(g, 0.14)
    m.add(board, PLANCHE, T.translate(-0.1, 0, 0))
    for z, reach in ((-0.07, 0.24), (0.0, 0.1), (0.075, 0.18)):
        m.add(pieces.hull([(0.73, 0.004, z - 0.045), (0.73, 0.004, z + 0.045), (0.73, 0.046, z - 0.045), (0.73, 0.046, z + 0.045),
                           (0.75 + reach, 0.02, z)]).shaded(g, 0.1), PLANCHE_CLAIRE)
    for x in (-0.72, 0.5):
        m.add(pieces.beam((x, 0.02, 0.05), (x + 0.02, 0.13, 0.05), 0.014, sides=5), ROUILLE)
        m.add(pieces.cylinder(0.018, 0.008, 6).moved(x + 0.02, 0.128, 0.05), ROUILLE)
    return m.rest()


# ---------------------------------------------------------------------- the young coconut palm
# The one that the hatchet fells: half as tall as the great ones, a thin pale trunk and four fronds,
# so that one tells them apart from afar. The same numbers draw its three states.
STIPE_JEUNE = M("stipe_jeune", 0xBCA580, 0.9)
PALME_JEUNE = M("palme_jeune", 0x8DBF48, 0.75, double_sided=True, tint=True, through=0.35)
YOUNG_SEED = sum((i + 1) * ord(c) for i, c in enumerate("jeune_cocotier"))
YOUNG_HEIGHT, YOUNG_RADIUS, NOTCH = 3.7, 0.095, 1.1


def young_coconut(v, name: str, half: float = 0.0, depth: float = 0.0, chips: int = 0) -> Model:
    g = v.gen
    trunk, top, _ = palm_trunk(g, YOUNG_HEIGHT, lean=0.22, radius=YOUNG_RADIUS, sides=v.sides(8),
                               segments=v.detail(18, 12, 8))
    green, _ = palm_crown(g, top, count=4, length=2.1, segments=v.detail(10, 7, 5), dead=0, droop=0.34)
    m = Model(name)
    if half > 0.0:
        left, cuts = notched(trunk, NOTCH, half, depth)
        solid = weld(merge(left, *cuts))
        solid.closed = trunk.closed
        m.add(Mesh(solid.vertices, solid.faces[:len(left.faces)], solid.colors[:len(left.faces)]), STIPE_JEUNE)
        m.add(Mesh(solid.vertices, solid.faces[len(left.faces):], solid.colors[len(left.faces):]), CUT_WOOD)
    else:
        m.add(trunk, STIPE_JEUNE)
    m.add(green, PALME_JEUNE)
    m.add(pieces.cone(0.11, 0.42, v.sides(7)).shaded(g, 0.1), PALME_JEUNE, T.translate(*(top - (0, 0.24, 0))))
    for _ in range(v.detail(chips, chips // 2, 0)):
        d, a = g.uniform(0.3, 0.65), g.uniform(-1.3, 1.3)
        chip = pieces.box(g.uniform(0.05, 0.1), 0.018, g.uniform(0.025, 0.04), bevel=0.005)
        m.add(chip.shaded(g, 0.15), CUT_WOOD, T.translate(d * math.sin(a), 0, d * math.cos(a)), T.rotate_y(g.uniform(0, TAU)))
    return m


@kit.model("jeune_cocotier", lods=3, seed=YOUNG_SEED, tags=TAGS + ("plante",))
def jeune_cocotier(v):
    """The young palm that is felled: 4.5 m, a thin pale trunk, four fronds. Three states with the
    same origin and shape: this one, 'jeune_cocotier_entaille_a' and '_b'; the notch is on +z, 1.1 m
    up."""
    return young_coconut(v, "jeune_cocotier")


@kit.model("jeune_cocotier_entaille_a", lods=3, seed=YOUNG_SEED, tags=TAGS + ("plante",))
def jeune_cocotier_entaille_a(v):
    """The young palm after the first blows."""
    return young_coconut(v, "jeune_cocotier_entaille_a", 0.07, 0.6, 5)


@kit.model("jeune_cocotier_entaille_b", lods=3, seed=YOUNG_SEED, tags=TAGS + ("plante",))
def jeune_cocotier_entaille_b(v):
    """The young palm about to fall."""
    return young_coconut(v, "jeune_cocotier_entaille_b", 0.14, 1.3, 10)


@kit.model("jeune_cocotier_souche", lods=2, tags=TAGS + ("plante",))
def jeune_cocotier_souche(v):
    """What is left of the young palm: its foot, 45 cm high, the pale cut and a few chips."""
    g = v.gen
    sides = v.sides(8)
    r = YOUNG_RADIUS
    foot = pieces.lathe([(r * 1.7, 0.0), (r * 1.3, 0.1), (r * 1.1, 0.22), (r, 0.44), (r * 0.96, 0.45)], sides)
    foot = foot.painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.09) % 2 == 0 else (0.8,) * 3).shaded(g, 0.1)
    m = Model("jeune_cocotier_souche").add(foot, STIPE_JEUNE)
    for mesh, mat in cut_face(r * 0.93, sides):
        m.add(mesh, mat, T.translate(0, 0.45, 0))
    for _ in range(v.detail(7, 3)):
        a, d = g.uniform(0, TAU), g.uniform(0.22, 0.5)
        chip = pieces.box(g.uniform(0.05, 0.1), 0.018, g.uniform(0.025, 0.045), bevel=0.005)
        m.add(chip.shaded(g, 0.15), CUT_WOOD, T.translate(d * math.cos(a), 0, d * math.sin(a)), T.rotate_y(g.uniform(0, TAU)))
    return m


@kit.model("jeune_cocotier_rondin", variants=2, ground=None, tags=TAGS + ("ressource",))
def jeune_cocotier_rondin(v):
    """A log of the young palm, 1.1 m along y and centred on its middle (as 'rondin', thinner and
    paler)."""
    g = v.gen
    sides, n, length = v.sides(8), 6, 1.1
    r = YOUNG_RADIUS * (1.02 - 0.1 * v.index)
    path = np.stack((np.zeros(n + 1), np.linspace(-length / 2, length / 2, n + 1), np.zeros(n + 1)), axis=1)
    radii = r * np.where(np.arange(n + 1) % 2 == 0, 1.05, 0.95)
    log = pieces.sweep(path, radii, sides=sides)
    log = log.painted(lambda c, n_: (1, 1, 1) if int((c[1] + 2) / (length / n)) % 2 == 0 else (0.8,) * 3).shaded(g, 0.1)
    m = Model("jeune_cocotier_rondin").add(log, STIPE_JEUNE)
    for mesh, mat in cut_face(r * 0.93, sides):
        m.add(mesh, mat, T.translate(0, length / 2, 0))
        m.add(mesh, mat, T.translate(0, -length / 2, 0), T.rotate_x(math.pi))
    return m
