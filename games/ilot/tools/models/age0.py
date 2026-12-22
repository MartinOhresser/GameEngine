"""Age 0, the wreck: the beach, its plants and stones, the wreck, the first camp, the hut in three
building stages, the rowboat, the first tools (held in first person) and the fish of the shore.

Front of every model: +z (glTF's convention); boats and fish have their bow or head at +z."""

from __future__ import annotations

import math

import numpy as np

from common import (BOIS_FLOTTE, BRAISE, BUCHE, CENDRE, CHARBON, CHAUME_PALME, COQUILLE, COQUILLE_ROSE, CORDE,
                    ECORCE, FER, FEUILLAGE, FEUILLAGE_SOMBRE, FLAMME, FLAMME_COEUR, FOUGERE, GALET, HERBE, MEMBRURE,
                    NACRE, NOIX, NOIX_VERTE, PALME, PALME_SECHE, PIERRE, PIERRE_SOMBRE, PLANCHE, PLANCHE_CLAIRE,
                    PLANCHE_SOMBRE, POTEAU, STIPE, TAU, VOILE_SALE, Material, Model, T, fish, kit, lin, merge, noise,
                    palm_crown, palm_trunk, pieces, plank_wall, thatch_roof)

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


@kit.model("buisson", variants=3, lods=2, tags=TAGS + ("plante",))
def buisson(v):
    """A low bush of a few lumpy masses."""
    g = v.gen
    blobs = []
    for k in range(int(g.integers(3, 6))):
        r = g.uniform(0.35, 0.7)
        a = g.uniform(0, TAU)
        d = g.uniform(0, 0.5)
        blobs.append(pieces.blob(r, g, subdivisions=v.detail(1, 0), squash=0.7).moved(d * math.cos(a), r * 0.55, d * math.sin(a)))
    mesh = merge(*blobs).displaced(lambda p: np.where(p[:, 1:2] < 0, p * (1, 0, 1), p)).shaded(g, 0.2)
    return Model("buisson").add(mesh, FEUILLAGE_SOMBRE if v.index == 2 else FEUILLAGE)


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
@kit.model("rocher", variants=4, lods=2, ground=0.2, tags=TAGS + ("pierre",))
def rocher(v):
    """A rock of the shore, about knee high, set a little into the sand."""
    g = v.gen
    size = g.uniform((0.9, 0.5, 0.7), (1.6, 1.0, 1.3))
    m = pieces.rock(size, g, points=v.detail(28, 14), flat=0.25, sink=0.1)
    return Model("rocher").add(m.shaded(g, 0.16), PIERRE_SOMBRE if v.index % 2 else PIERRE)


@kit.model("rocher_grand", variants=3, lods=2, ground=0.5, tags=TAGS + ("pierre",))
def rocher_grand(v):
    """A large rock made of several blocks leaning on one another."""
    g = v.gen
    blocks = []
    for k in range(int(g.integers(2, 4))):
        s = g.uniform((1.6, 1.2, 1.4), (3.2, 2.6, 2.6)) * (1.0 if k == 0 else 0.7)
        a = g.uniform(0, TAU)
        d = 0.0 if k == 0 else g.uniform(0.8, 1.5)
        blocks.append(pieces.rock(s, g, points=v.detail(30, 16), flat=0.2, sink=0.4).at(
            T.translate(d * math.cos(a), 0, d * math.sin(a)), T.rotate_y(g.uniform(0, TAU)), T.rotate_z(g.uniform(-0.15, 0.15))))
    m = merge(*blocks).displaced(lambda p: np.where(p[:, 1:2] < -0.4, p * (1, 0, 1) - (0, 0.4, 0), p))
    return Model("rocher_grand").add(m.shaded(g, 0.18), PIERRE)


@kit.model("galets", variants=3, tags=TAGS + ("pierre",))
def galets(v):
    """A few smooth pebbles."""
    g = v.gen
    stones = []
    for k in range(int(g.integers(3, 7))):
        s = g.uniform((0.08, 0.04, 0.06), (0.22, 0.1, 0.16))
        stones.append(pieces.rock(s, g, points=12, flat=0.35).at(
            T.translate(g.uniform(-0.25, 0.25), 0, g.uniform(-0.25, 0.25)), T.rotate_y(g.uniform(0, TAU))).shaded(g, 0.2))
    return Model("galets").add(merge(*stones), GALET)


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


@kit.model("noix_de_coco", variants=3, tags=TAGS + ("ressource",))
def noix_de_coco(v):
    """A coconut in its husk: ripe and brown, green, or split open."""
    g = v.gen
    nut = pieces.icosphere(1.0, 1).at(T.scale(0.12, 0.14, 0.13)).jittered(0.008, g)
    lo, _ = nut.bounds()
    nut = nut.moved(0, -lo[1], 0).shaded(g, 0.18)
    m = Model("noix_de_coco")
    if v.index < 2:
        m.add(nut.at(T.rotate_z(math.pi / 2 * 0.85)).moved(0, 0.015, 0), NOIX if v.index == 0 else NOIX_VERTE)
    else:
        half = nut.displaced(lambda p: np.minimum(p, (9, 0.13, 9)))
        m.add(half, NOIX)
        m.add(pieces.cylinder(0.095, 0.012, 9).moved(0, 0.125, 0), Material("chair_coco", 0xF4EEE2, roughness=0.6))
    return m.rest()


# ---------------------------------------------------------------------- the wreck
@kit.model("epave", lods=2, ground=1.05, tags=TAGS + ("epave",))
def epave(v):
    """The ship that brought the player: its stern lies on its side in the sand, the bow torn
    away; bare ribs, a broken mast and a torn sail."""
    g = v.gen
    L, B, D = 20.0, 6.0, 4.0
    m = Model("epave")
    ship = Model("coque")
    hull = pieces.boat_hull(L, B, D, stations=v.detail(16, 9), across=v.detail(8, 5), thickness=0.18, start=-0.5, end=0.08)
    hull = hull.painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.42) % 2 == 0 else (0.86, 0.84, 0.82)).shaded(g, 0.12)
    ship.add(hull, PLANCHE)
    half_beam, gunwale = pieces.hull_shape(L, B, D)
    ribs = []
    for k in range(9):
        x = L * 0.1 + k * 1.05
        b = max(half_beam(x), 0.2)
        gw = gunwale(x)
        s = np.linspace(-1, 1, 11)
        keep = s <= (1.0 if k % 3 else g.uniform(0.0, 0.6))
        keep &= s >= (-1.0 if k % 4 else -g.uniform(0.2, 0.7))
        s = s[keep]
        if len(s) < 3:
            continue
        path = np.stack((np.full_like(s, x), gw * np.abs(s) ** 2.2 + 0.05, b * s * 0.98), axis=1)
        ribs.append(pieces.sweep(path, 0.11, sides=4, start=0.125))
    ship.add(merge(*ribs).shaded(g, 0.15), MEMBRURE)
    ship.add(pieces.beam((-L / 2, 0.0, 0), (L * 0.42, 0.0, 0), 0.32).shaded(g, 0.1), PLANCHE_SOMBRE)        # keel
    gw = gunwale(0.0)
    ship.add(pieces.beam((-L / 2 + 0.2, gw, 0), (L * 0.08, gw, 0), 0.24, up=(0, 0, 1)).moved(0, 0, B / 2 - 0.1), PLANCHE_SOMBRE)
    # The broken mast and a yard with a torn sail.
    mx = -L * 0.12
    ship.add(pieces.beam((mx, 0.2, 0), (mx, gw + 6.5, 0), 0.36, sides=v.sides(8), top_scale=0.7).shaded(g, 0.1), PLANCHE_SOMBRE)
    ship.add(pieces.beam((mx, gw + 6.5, 0), (mx + 1.2, gw + 8.0, 1.6), 0.24, sides=v.sides(7)), PLANCHE_SOMBRE)
    ship.add(pieces.beam((mx - 0.2, gw + 5.6, -2.6), (mx - 0.2, gw + 5.6, 2.8), 0.16, sides=v.sides(6)), PLANCHE_SOMBRE)
    sail = pieces.sail(5.0, 3.6, belly=0.8, cols=v.detail(7, 4), rows=v.detail(6, 3), gen=g, torn=0.45, sag=0.6)
    ship.add(sail.shaded(g, 0.1), VOILE_SALE, T.translate(mx - 0.1, gw + 2.0, 0.1), T.rotate_y(math.pi / 2 + 0.15))
    # The rudder, still hanging at the stern.
    ship.add(pieces.box(0.2, 3.4, 1.2, bevel=0.03).shaded(g, 0.1), PLANCHE_SOMBRE, T.translate(-L / 2 - 0.35, 0.2, 0))
    # Lay the ship on its side, half buried.
    tilt = T.compose(T.translate(0, -1.2, 0), T.rotate_x(0.62), T.rotate_z(0.06))
    for mesh, mat in ship.root.parts:
        m.add(mesh, mat, tilt)
    # Planks torn from the bow, scattered beside it.
    for k in range(6):
        p = pieces.plank(g.uniform(1.5, 3.2), 0.3, 0.07, g, wobble=0.08).shaded(g, 0.1)
        m.add(p, PLANCHE, T.translate(L * 0.14 + g.uniform(0, 4), 0.0, g.uniform(-3, 3)), T.rotate_y(g.uniform(0, TAU)),
              T.rotate_x(g.uniform(-0.1, 0.1)))
    m.socket("carnet", T.translate(-6.0, 0.4 - 1.2, 0.5))
    return m.rest(sink=1.0, centre=True)


@kit.model("debris", variants=4, ground=0.05, tags=TAGS + ("epave", "ressource"))
def debris(v):
    """What the sea brings back from the wreck: a crate, a barrel, a bundle of planks, a coil of rope."""
    g = v.gen
    m = Model("debris")
    if v.index == 0:
        s = 0.75
        m.add(pieces.box(s, s * 0.8, s * 0.9, bevel=0.02).shaded(g, 0.15), PLANCHE_CLAIRE)
        for y in (0.04, s * 0.8 - 0.04):
            for a in range(4):
                w = s if a % 2 == 0 else s * 0.9
                m.add(pieces.box(w + 0.03, 0.07, 0.05), PLANCHE_SOMBRE, T.rotate_y(a * math.pi / 2),
                      T.translate(0, y - 0.035, (s * 0.9 if a % 2 == 0 else s) / 2))
        m.root.parts = [(mesh.at(T.rotate_y(0.3), T.rotate_z(0.0)), mat) for mesh, mat in m.root.parts]
    elif v.index == 1:
        barrel = pieces.lathe([(0.28, 0.0), (0.33, 0.2), (0.35, 0.4), (0.33, 0.6), (0.28, 0.8)], 12)
        barrel = barrel.painted(lambda c, n: (1, 1, 1) if int((math.atan2(c[2], c[0]) + 4) * 12 / TAU) % 2 else (0.86, 0.86, 0.86))
        hoops = [pieces.torus(0.335, 0.02, 12, 4).moved(0, y, 0) for y in (0.14, 0.66)]
        lie = T.compose(T.translate(0, 0.33, 0), T.rotate_z(math.pi / 2), T.translate(0, -0.4, 0))
        m.add(barrel.shaded(g, 0.1), PLANCHE, lie)
        m.add(merge(*hoops), FER, lie)
    elif v.index == 2:
        for k in range(5):
            p = pieces.plank(g.uniform(1.6, 2.4), 0.26, 0.05, g, wobble=0.05).shaded(g, 0.1)
            m.add(p, PLANCHE if k % 2 else PLANCHE_CLAIRE, T.translate(g.uniform(-0.2, 0.2), 0.05 * (k // 2), (k - 2) * 0.24),
                  T.rotate_y(g.uniform(-0.15, 0.15)))
        m.add(pieces.torus(0.3, 0.025, 10, 4).at(T.rotate_z(math.pi / 2)).moved(0.4, 0.3, 0), CORDE)
    else:
        coils = [pieces.torus(0.26 - k * 0.012, 0.03, 14, 5).moved(0, 0.03 + k * 0.05, 0) for k in range(5)]
        m.add(merge(*coils).shaded(g, 0.1), CORDE)
    return m


# ---------------------------------------------------------------------- the camp
@kit.model("feu_de_camp", variants=2, ground=0.05, tags=TAGS + ("camp",))
def feu_de_camp(v):
    """A fire ringed with stones; v.letter a: lit (flames and embers in node 'flammes'), b: out."""
    g = v.gen
    m = Model("feu_de_camp")
    stones = []
    for k in range(10):
        a = k * TAU / 10 + g.uniform(-0.1, 0.1)
        s = g.uniform((0.22, 0.16, 0.2), (0.34, 0.24, 0.3))
        stones.append(pieces.rock(s, g, points=12, flat=0.3, sink=0.03).at(T.translate(0.62 * math.cos(a), 0, 0.62 * math.sin(a)),
                                                                           T.rotate_y(-a)).shaded(g, 0.2))
    m.add(merge(*stones), PIERRE_SOMBRE)
    m.add(pieces.cylinder(0.5, 0.03, 10).shaded(g, 0.2), CENDRE)
    logs = []
    for k in range(6):
        a = k * TAU / 6 + g.uniform(-0.15, 0.15)
        logs.append(pieces.beam((0.48 * math.cos(a), 0.02, 0.48 * math.sin(a)), (0.05 * math.cos(a), 0.72, 0.05 * math.sin(a)),
                                g.uniform(0.07, 0.1), sides=6).shaded(g, 0.15))
    charred = merge(*logs).painted(lambda c, n: (1, 1, 1) if c[1] > 0.35 else (0.45, 0.4, 0.38))
    m.add(charred, BUCHE if v.index == 0 else CHARBON)
    if v.index == 0:
        flames = m.child("flammes")
        outer = [pieces.cone(0.24, 0.85, 6).at(T.rotate_y(k * 0.9), T.rotate_z(0.12 * (k - 1))).moved(0.06 * (k - 1), 0.05, 0.04 * k)
                 for k in range(3)]
        flames.add(merge(*outer), FLAMME)
        flames.add(pieces.cone(0.14, 0.6, 5).moved(0, 0.05, 0), FLAMME_COEUR)
        embers = [pieces.rock((0.12, 0.06, 0.1), g, points=8).moved(g.uniform(-0.25, 0.25), 0.02, g.uniform(-0.25, 0.25))
                  for _ in range(7)]
        flames.add(merge(*embers), BRAISE)
    m.socket("feu", T.translate(0, 0.35, 0))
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
    fronds = []
    rows = v.detail(7, 4)
    for k in range(rows):
        x = -W / 2 + (k + 0.5) * W / rows
        f = pieces.frond(math.hypot(H, Dp) + 0.5, 0.7, droop=0.05, segments=v.detail(8, 5), gen=g, rise=0.0, fold=0.15)
        fronds.append(f.at(T.translate(x + g.uniform(-0.08, 0.08), H + 0.15, Dp / 2 + 0.05), T.rotate_y(math.pi / 2),
                           T.rotate_z(-slope), T.rotate_x(g.uniform(-0.15, 0.15))).shaded(g, 0.2))
    m.add(merge(*fronds), PALME_SECHE if v.index else PALME)
    bed = [pieces.frond(1.9, 0.55, droop=0.0, segments=5, gen=g, rise=0.0, fold=-0.05).at(
        T.translate(-0.9 + k * 0.45, 0.03, -0.85), T.rotate_y(-math.pi / 2 + g.uniform(-0.1, 0.1))) for k in range(4)]
    m.add(merge(*bed).shaded(g, 0.2), PALME_SECHE)
    return m.rest()


# ---------------------------------------------------------------------- the hut, in three stages
HUT_W, HUT_D, HUT_H, FLOOR = 4.2, 3.4, 2.3, 0.7


def hut_base(m, g, floor_part: float):
    """Stilts on stone footings, beams, and a part of the floor (0 to 1)."""
    posts, stones = [], []
    for x in (-HUT_W / 2 + 0.15, 0.0, HUT_W / 2 - 0.15):
        for z in (-HUT_D / 2 + 0.15, HUT_D / 2 - 0.15):
            posts.append(pieces.beam((x, 0.0, z), (x, FLOOR, z), 0.18).shaded(g, 0.12))
            stones.append(pieces.rock((0.42, 0.18, 0.4), g, points=12, flat=0.4).moved(x, 0, z).shaded(g, 0.2))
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


@kit.model("cabane", variants=3, lods=2, ground=0.05, tags=TAGS + ("batiment", "chantier"))
def cabane(v):
    """The hut the player keeps until the end, in three building stages: a (footings, beams, half
    the floor, planks waiting), b (floor, frame, roof frame, the back wall), c (finished: plank
    walls, thatched gable roof, door, window with its shutter, porch and steps)."""
    g = v.gen
    stage = v.index
    m = Model("cabane")
    hut_base(m, g, 0.45 if stage == 0 else 1.0)
    top = FLOOR + HUT_H
    if stage == 0:
        for k in range(6):
            p = pieces.plank(2.4, 0.24, 0.05, g, wobble=0.04).shaded(g, 0.1)
            m.add(p, PLANCHE_CLAIRE, T.translate(0.4, 0.05 * (k // 2) + 0.0, HUT_D / 2 + 0.5 + (k % 2) * 0.26),
                  T.rotate_y(g.uniform(-0.08, 0.08)))
        m.add(merge(*[pieces.torus(0.22 - k * 0.012, 0.025, 12, 4).moved(0, 0.025 + k * 0.045, 0) for k in range(4)]),
              CORDE, T.translate(-1.4, 0, HUT_D / 2 + 0.6))
        return m
    hut_frame(m, g, roof_frame=stage == 1)
    door = (-0.5, 0.45, 0.0, 1.9)
    window = (0.75, 1.55, 0.9, 1.6)
    back = plank_wall(g, HUT_W - 0.1, HUT_H, openings=())
    m.add(back, PLANCHE, T.translate(0, FLOOR, -HUT_D / 2 + 0.06), T.rotate_y(math.pi))
    if stage == 1:
        m.add(plank_wall(g, HUT_W - 0.1, HUT_H * 0.45), PLANCHE, T.translate(0, FLOOR, HUT_D / 2 - 0.06))
        return m
    m.add(plank_wall(g, HUT_W - 0.1, HUT_H, openings=(door, window)), PLANCHE, T.translate(0, FLOOR, HUT_D / 2 - 0.06))
    for side in (-1, 1):
        wall = plank_wall(g, HUT_D - 0.1, HUT_H, openings=((-0.4, 0.4, 0.95, 1.55),) if side > 0 else ())
        m.add(wall, PLANCHE, T.translate(side * (HUT_W / 2 - 0.06), FLOOR, 0), T.rotate_y(side * math.pi / 2))
        gable = pieces.section([(-HUT_D / 2, 0.0), (HUT_D / 2, 0.0), (0.0, 1.3)], 0.08)
        m.add(gable.shaded(g, 0.1), PLANCHE_SOMBRE, T.translate(side * (HUT_W / 2 - 0.06), top, 0))
    roof = thatch_roof(g, HUT_W, HUT_D, 1.3, overhang=0.45, rows=v.detail(5, 3))
    m.add(roof, CHAUME_PALME, T.translate(0, top, 0))
    # Door, window frame and shutter, porch rail.
    zf = HUT_D / 2 - 0.02
    leaf = merge(*[pieces.box(0.19, 1.88, 0.05, bevel=0.01).moved(-0.4 + k * 0.2, 0, 0).shaded(g, 0.1) for k in range(5)])
    m.add(leaf, PLANCHE_SOMBRE, T.translate(-0.02, FLOOR + 0.01, zf + 0.02))
    m.add(pieces.box(0.06, 0.06, 0.05), FER, T.translate(0.3, FLOOR + 1.0, zf + 0.07))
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
    steps = [pieces.box(1.0, 0.06, 0.3, bevel=0.01).moved(0, FLOOR - (k + 1) * 0.23, HUT_D / 2 + 1.0 + k * 0.28).shaded(g, 0.1)
             for k in range(3)]
    steps += [pieces.beam((sx * 0.5, 0, HUT_D / 2 + 1.9), (sx * 0.5, FLOOR, HUT_D / 2 + 0.9), 0.08) for sx in (-1, 1)]
    m.add(merge(*steps), PLANCHE)
    m.socket("porte", T.translate(0, FLOOR, HUT_D / 2 + 0.1))
    m.socket("lanterne", T.translate(-0.9, FLOOR + 2.1, HUT_D / 2 + 0.6))
    return m


# ---------------------------------------------------------------------- boats and tools
@kit.model("barque", lods=2, tags=TAGS + ("bateau",))
def barque(v):
    """The rowboat rebuilt from the wreck: planked hull, three thwarts, two oars; bow at +z."""
    g = v.gen
    L, B, D = 3.8, 1.35, 0.6
    shape = dict(bow=1.8, stern=0.55, sheer=0.35, bottom=1.5)
    hull = pieces.boat_hull(L, B, D, stations=v.detail(18, 10), across=v.detail(7, 4), thickness=0.04, **shape)
    hull = hull.painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.11) % 2 == 0 else (0.88, 0.86, 0.84)).shaded(g, 0.08)
    half_beam, gunwale = pieces.hull_shape(L, B, D, **shape)
    inside = []
    for x in (-0.9, 0.0, 0.85):
        b = half_beam(x) - 0.05
        inside.append(pieces.box(0.24, 0.04, 2 * b).moved(x, gunwale(x) * 0.62, 0).shaded(g, 0.08))
    rails = []
    for side in (-1, 1):
        xs = np.linspace(-L / 2 + 0.03, L / 2 - 0.06, 12)
        path = np.stack((xs, [gunwale(x) + 0.01 for x in xs], [side * (half_beam(x) - 0.02) for x in xs]), axis=1)
        rails.append(pieces.sweep(path, 0.035, sides=4, start=0.125))
    oars = []
    for side in (-1, 1):
        a = np.array((-0.6, gunwale(0) + 0.06, side * 0.45))
        b = a + (1.9, 0.05, side * 0.25)
        oars.append(pieces.beam(a, b, 0.045, sides=6))
        oars.append(pieces.box(0.5, 0.025, 0.14, bevel=0.005).at(T.translate(*b), T.rotate_y(-side * 0.13), T.translate(0.18, -0.01, 0)))
    m = Model("barque")
    bow = T.rotate_y(-math.pi / 2)
    m.add(hull, PLANCHE_CLAIRE, bow)
    m.add(merge(pieces.beam((-L / 2 - 0.02, 0.0, 0), (L / 2 - 0.15, 0.0, 0), 0.07),
                pieces.beam((L / 2 - 0.2, 0.0, 0), (L / 2 + 0.03, gunwale(L / 2) + 0.06, 0), 0.07)).shaded(g, 0.1),
          PLANCHE_SOMBRE, bow)
    m.add(merge(*inside, *rails), PLANCHE_SOMBRE, bow)
    m.add(merge(*oars).shaded(g, 0.1), PLANCHE_CLAIRE, bow)
    m.socket("rameur", bow, T.translate(0.0, gunwale(0) * 0.62 + 0.03, 0))
    return m.rest()


@kit.model("canne_peche", tags=TAGS + ("outil", "vue_fps"))
def canne_peche(v):
    """The makeshift fishing rod: a cane with knots, a cord grip, a line wound on a stick. Held in
    first person: socket_grip is the hand, socket_bout the tip where the line leaves."""
    g = v.gen
    L = 2.3
    t = np.linspace(0, 1, 13)
    path = np.stack((0.12 * t ** 2, L * t, np.zeros_like(t)), axis=1)
    rod = pieces.sweep(path, 0.022 * (1 - 0.65 * t), sides=7)
    knots = [pieces.torus(0.023 * (1 - 0.65 * k / 6), 0.006, 8, 4).moved(*path[2 * k]) for k in range(1, 6)]
    m = Model("canne_peche")
    m.add(rod.shaded(g, 0.08), Material("bambou", 0xB7A06A, roughness=0.55))
    m.add(merge(*knots), Material("bambou_noeud", 0x8C7442, roughness=0.6))
    m.add(merge(*[pieces.torus(0.026, 0.007, 8, 4).moved(0, 0.08 + k * 0.022, 0) for k in range(12)]), CORDE)
    spool = pieces.beam((-0.07, 0.42, 0.03), (0.07, 0.42, 0.03), 0.025, sides=6)
    m.add(spool, POTEAU)
    m.add(pieces.cylinder(0.035, 0.1, 10).at(T.translate(0, 0.42, 0.03), T.rotate_z(math.pi / 2), T.translate(0, -0.05, 0)), CORDE)
    m.socket("grip", T.translate(0, 0.2, 0))
    m.socket("bout", T.translate(*path[-1]))
    return m


@kit.model("hachette_pierre", tags=TAGS + ("outil", "vue_fps"))
def hachette_pierre(v):
    """A stone hatchet: a knapped head lashed to a bent wooden handle. socket_grip is the hand."""
    g = v.gen
    m = Model("hachette_pierre")
    t = np.linspace(0, 1, 7)
    path = np.stack((0.04 * np.sin(t * math.pi), 0.48 * t, np.zeros_like(t)), axis=1)
    m.add(pieces.sweep(path, 0.02 * (1 + 0.25 * t), sides=7).shaded(g, 0.1), ECORCE)
    pts = []
    for k in range(18):
        a = g.uniform(0, TAU)
        r = g.uniform(0.6, 1.0)
        x = g.uniform(-1, 1)
        w = 1 - 0.55 * abs(x) if x < 0 else 1 - 0.2 * x
        pts.append((0.1 * x, 0.045 * math.sin(a) * r * w, 0.022 * math.cos(a) * r * (1.25 - 0.6 * (x + 1) / 2)))
    pts += [(0.115, 0.05, 0.0), (0.115, -0.05, 0.0), (-0.085, 0.0, 0.0)]
    head = pieces.hull(pts).shaded(g, 0.25)
    m.add(head, Material("silex", 0x77726E, roughness=0.45), T.translate(0.04, 0.43, 0))
    lash = [pieces.torus(0.03, 0.006, 8, 4).at(T.translate(0.0, 0.43 + dy, 0), T.rotate_z(0.5 * s)) for dy, s in
            ((-0.02, 1), (0.0, -1), (0.02, 1), (0.035, -1))]
    m.add(merge(*lash), CORDE)
    m.socket("grip", T.translate(0, 0.12, 0))
    return m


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
