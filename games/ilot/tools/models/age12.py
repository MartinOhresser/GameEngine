"""Ages 1 and 2, stone and iron: houses that grow in place (the hut, then stone and timber), the
lighthouse, the windmill, the forge, the pier, the caravel, lanterns and the islanders.

Lights that the engine switches on at night are in a child node named 'lumieres' (windows) or
'lumiere' (a lamp); parts that turn are in their own node ('ailes' of the mill, turning around
the node's z axis). Front of every model: +z."""

from __future__ import annotations

import math

import numpy as np

from common import (CHAUME, CORDE, FER, PIERRE, PIERRE_SOMBRE, PLANCHE, PLANCHE_CLAIRE, PLANCHE_SOMBRE, POTEAU, TAU,
                    VOILE, BRAISE, M, Model, T, kit, lin, merge, pieces, plank_wall)

TAGS1 = ("age1",)
TAGS2 = ("age2",)

ENDUIT = M("enduit", 0xEADFC8, 0.9, tint=True)
TORCHIS = M("torchis", 0xB89A70, 0.95, tint=True)
COLOMBAGE = M("colombage", 0x4E3524, 0.85)
TUILE = M("tuile", 0xA9583B, 0.8, tint=True)
ARDOISE = M("ardoise", 0x5D6470, 0.7)
PIERRE_TAILLEE = M("pierre_taillee", 0xB3A894, 0.9)
VITRE = M("vitre", 0x2A3038, 0.15, 0.2)
LUMIERE_FENETRE = M("lumiere_fenetre", 0x110800, 0.6, emissive=0xFFA24A, emissive_strength=3.0)
LUMIERE_LAMPE = M("lumiere_lampe", 0x110800, 0.6, emissive=0xFFC070, emissive_strength=5.0)
LENTILLE = M("lentille", 0x111008, 0.3, emissive=0xFFF0C8, emissive_strength=10.0)
BLANC = M("chaux", 0xF1EDE4, 0.85)
ROUGE = M("rouge", 0xA8322C, 0.8)
NOIR = M("fer_noir", 0x2B2622, 0.5, 0.6)
COQUE = M("coque", 0x6C4E36, 0.8)
TOILE_VOILE = M("toile", 0xE8DCC4, 0.9, double_sided=True)
DRAPEAU = M("drapeau", 0xB8402E, 0.85, double_sided=True, tint=True)
PEAU = M("peau", 0xFFFFFF, 0.7)
VETEMENT = M("vetement", 0xFFFFFF, 0.9, tint=True)
CHEVEUX = M("cheveux", 0xFFFFFF, 0.8)
CUIR = M("cuir", 0x3E2A1C, 0.7)
PAILLE = M("paille", 0xD8BC78, 0.9)


def windows(model, rects, depth_z, gen):
    """Dark panes with a frame on a wall facing +z at depth_z, and the same panes lit in the
    node 'lumieres'. rects: (x, y, w, h)."""
    glass, frames, lit = [], [], []
    for x, y, w, h in rects:
        glass.append(pieces.box(w, h, 0.04).moved(x, y, depth_z))
        lit.append(pieces.box(w * 0.92, h * 0.92, 0.02).moved(x, y + h * 0.04, depth_z + 0.025))
        for dy in (-0.05, h):
            frames.append(pieces.box(w + 0.16, 0.06, 0.08).moved(x, y + dy, depth_z))
        frames.append(pieces.box(0.05, h, 0.06).moved(x, y, depth_z + 0.01))
    return merge(*glass), merge(*frames).shaded(gen, 0.1), merge(*lit)


def facing(mesh, angle):
    return mesh.transformed(T.rotate_y(angle))


# ---------------------------------------------------------------------- houses that grow in place
@kit.model("maison_1", variants=3, lods=2, tags=TAGS1 + ("batiment", "maison"))
def maison_1(v):
    """Level 1 of a house plot: a round hut of wattle and daub under a layered thatch cone, its door
    towards +z. Fits the footprint of maison_2, which replaces it on the same plot."""
    g = v.gen
    r = g.uniform(1.9, 2.2)
    h = g.uniform(1.7, 2.0)
    sides = v.sides(14)
    m = Model("maison_1")
    wall = pieces.cylinder(r, h, sides).painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.35) % 2 else (0.9, 0.88, 0.84))
    m.add(wall.shaded(g, 0.1), TORCHIS)
    stakes = [pieces.beam((r * math.cos(a), 0, r * math.sin(a)), (r * math.cos(a), h + 0.05, r * math.sin(a)), 0.1, sides=5)
              for a in np.arange(sides) * TAU / sides + TAU / sides / 2]
    m.add(pieces.cylinder(r + 0.12, 0.25, sides), PIERRE_SOMBRE)
    m.add(merge(*stakes).shaded(g, 0.12), POTEAU)
    roof = []
    for k, (rr, hh, y) in enumerate(((r + 0.65, 1.3, h - 0.25), (r * 0.72, 1.2, h + 0.55), (r * 0.38, 0.9, h + 1.3))):
        cone = pieces.cylinder(rr, hh, sides, top=rr * 0.25 if k < 2 else 0.05).moved(0, y, 0)
        roof.append(cone.jittered(0.03, g))
    m.add(merge(*roof).shaded(g, 0.18), CHAUME)
    m.add(pieces.box(0.85, 1.55, 0.12, bevel=0.02), PLANCHE_SOMBRE, T.translate(0, 0.25, r - 0.02))
    m.add(pieces.beam((-0.5, 1.85, r + 0.05), (0.5, 1.85, r + 0.05), 0.1, sides=5), POTEAU)
    m.child("lumieres").add(pieces.box(0.4, 0.3, 0.04), LUMIERE_FENETRE, T.rotate_y(0.9), T.translate(0, 1.05, r + 0.01))
    m.socket("porte", T.translate(0, 0, r + 0.1))
    m.socket("fumee", T.translate(0, h + 2.3, 0))
    return m


@kit.model("maison_2", variants=3, lods=2, tags=TAGS2 + ("batiment", "maison"))
def maison_2(v):
    """Level 2 of a house plot: a stone ground floor, a timber-framed upper floor, a tiled or slate
    gable roof, a chimney; windows lit at night in the node 'lumieres'."""
    g = v.gen
    w, d = g.uniform(4.6, 5.4), g.uniform(4.0, 4.4)
    h0, h1 = 2.5, 2.2
    m = Model("maison_2")
    m.add(pieces.box(w + 0.3, 0.35, d + 0.3, bevel=0.04).shaded(g, 0.15), PIERRE_SOMBRE)
    stone = pieces.box(w, h0, d, bevel=0.03).moved(0, 0.3, 0)
    stone = stone.painted(lambda c, n: (1, 1, 1) if (int(c[1] / 0.32) + int((c[0] + c[2]) / 0.6)) % 2 else (0.9, 0.88, 0.85))
    m.add(stone.shaded(g, 0.1), PIERRE_TAILLEE)
    y1 = 0.3 + h0
    m.add(pieces.box(w + 0.16, h1, d + 0.16).moved(0, y1, 0).shaded(g, 0.05), ENDUIT if v.index != 1 else TORCHIS)
    timber = []
    for sx in (-1, -0.33, 0.33, 1):
        for sz in (-1, 1):
            timber.append(pieces.box(0.16, h1, 0.06).moved(sx * (w / 2 + 0.02), y1, sz * (d / 2 + 0.1)))
    for sz in (-1, 1):
        for y in (y1, y1 + h1 - 0.15):
            timber.append(pieces.box(w + 0.3, 0.15, 0.07).moved(0, y, sz * (d / 2 + 0.11)))
        for x0 in (-w / 2, w / 2 - w / 3):
            timber.append(pieces.beam((x0 + 0.1, y1 + 0.1, sz * (d / 2 + 0.11)), (x0 + w / 3 - 0.1, y1 + h1 - 0.15, sz * (d / 2 + 0.11)),
                                      0.12, up=(0, 0, 1)))
    for sx in (-1, 1):
        for z in (-d / 2, 0.0, d / 2):
            timber.append(pieces.box(0.06, h1, 0.16).moved(sx * (w / 2 + 0.1), y1, z * 0.98))
        timber.append(pieces.box(0.07, 0.15, d + 0.3).moved(sx * (w / 2 + 0.11), y1, 0))
    m.add(merge(*timber).shaded(g, 0.12), COLOMBAGE)
    top = y1 + h1
    rh = d * 0.5
    roof = pieces.gable_roof(w + 0.2, d + 0.2, rh, overhang=0.45, thickness=0.16)
    roof = roof.painted(lambda c, n: (1, 1, 1) if int((c[1] + 10) / 0.28) % 2 else (0.86, 0.84, 0.82))
    m.add(roof.shaded(g, 0.1), TUILE if v.index != 2 else ARDOISE, T.translate(0, top, 0))
    for sx in (-1, 1):
        gable = pieces.section([(-d / 2 - 0.08, 0.0), (d / 2 + 0.08, 0.0), (0.0, rh)], 0.16)
        m.add(gable.shaded(g, 0.05), ENDUIT if v.index != 1 else TORCHIS, T.translate(sx * (w / 2 + 0.02), top, 0))
    if v.index != 1:
        cx = w * 0.28
        m.add(pieces.box(0.7, rh + 1.3, 0.7, bevel=0.03).shaded(g, 0.15), PIERRE_TAILLEE, T.translate(cx, top, -d * 0.18))
        m.add(pieces.box(0.85, 0.15, 0.85), PIERRE_SOMBRE, T.translate(cx, top + rh + 1.3, -d * 0.18))
        m.socket("fumee", T.translate(cx, top + rh + 1.5, -d * 0.18))
    door = pieces.box(1.0, 1.95, 0.1, bevel=0.015).painted(lambda c, n: (1, 1, 1) if int((c[0] + 1) / 0.2) % 2 else (0.85, 0.85, 0.85))
    m.add(door.shaded(g, 0.1), PLANCHE_SOMBRE, T.translate(-w * 0.22, 0.32, d / 2 + 0.02))
    m.add(pieces.box(1.3, 0.12, 0.25), PIERRE_SOMBRE, T.translate(-w * 0.22, 2.27, d / 2 + 0.05))
    front = [(w * 0.18, 0.95, 0.75, 0.9), (w * 0.18, y1 + 0.6, 0.75, 0.95), (-w * 0.22, y1 + 0.6, 0.75, 0.95)]
    glass, frames, lit = windows(m, front, d / 2 + 0.12, g)
    side = [(0.0, y1 + 0.6, 0.7, 0.9), (0.0, 0.95, 0.6, 0.8)]
    g2, f2, l2 = windows(m, side, w / 2 + 0.12, g)
    m.add(merge(glass, facing(g2, math.pi / 2)), VITRE)
    m.add(merge(frames, facing(f2, math.pi / 2)), COLOMBAGE)
    m.child("lumieres").add(merge(lit, facing(l2, math.pi / 2)), LUMIERE_FENETRE)
    m.socket("porte", T.translate(-w * 0.22, 0.3, d / 2 + 0.2))
    return m


# ---------------------------------------------------------------------- landmarks
@kit.model("phare", lods=2, ground=0.05, tags=TAGS2 + ("batiment", "monument"))
def phare(v):
    """The stone lighthouse, the work that ends the age of iron: a white tower with red bands, a
    gallery, a lantern room whose light is the node 'lumiere'."""
    g = v.gen
    sides = v.sides(16)
    m = Model("phare")
    m.add(pieces.lathe([(4.0, 0.0), (4.0, 1.2), (3.6, 2.0), (0.0, 2.0)], sides).shaded(g, 0.12), PIERRE_SOMBRE)
    H = 15.0
    tower = pieces.lathe([(2.6, 2.0), (2.35, 7.0), (2.0, 12.0), (1.75, 2.0 + H)], sides)
    bands = lambda c, n: (1, 1, 1) if not (5.0 < c[1] < 7.0 or 10.5 < c[1] < 12.5) else lin(0xA8322C)
    m.add(tower.painted(bands).shaded(g, 0.06), BLANC)
    top = 2.0 + H
    m.add(pieces.cylinder(2.6, 0.35, sides).moved(0, top, 0).shaded(g, 0.1), PIERRE_SOMBRE)
    rail = [pieces.beam((2.45 * math.cos(a), top + 0.35, 2.45 * math.sin(a)), (2.45 * math.cos(a), top + 1.3, 2.45 * math.sin(a)),
                        0.06, sides=4) for a in np.arange(v.detail(20, 12)) * TAU / v.detail(20, 12)]
    rail.append(pieces.torus(2.45, 0.05, sides, 4).moved(0, top + 1.3, 0))
    m.add(merge(*rail), NOIR)
    m.add(pieces.cylinder(1.35, 2.0, 10).moved(0, top + 0.35, 0), VITRE)
    frame = [pieces.beam((1.38 * math.cos(a), top + 0.35, 1.38 * math.sin(a)), (1.38 * math.cos(a), top + 2.35, 1.38 * math.sin(a)), 0.08)
             for a in np.arange(10) * TAU / 10]
    m.add(merge(*frame), NOIR)
    m.add(pieces.cone(1.75, 1.6, sides).moved(0, top + 2.35, 0).shaded(g, 0.08), ROUGE)
    m.add(merge(pieces.icosphere(0.22, 1).moved(0, top + 4.1, 0), pieces.beam((0, top + 3.8, 0), (0, top + 4.6, 0), 0.05)), NOIR)
    m.child("lumiere").add(pieces.cylinder(1.37, 1.9, 10).moved(0, top + 0.4, 0), LENTILLE)
    m.add(pieces.box(1.1, 2.1, 0.3, bevel=0.03), PLANCHE_SOMBRE, T.translate(0, 2.0, 2.52))
    slits = [pieces.box(0.35, 0.8, 0.3).at(T.rotate_y(0.0), T.translate(0, y, r)) for y, r in ((8.2, 2.2), (13.2, 1.9))]
    m.add(merge(*slits), VITRE)
    m.socket("lumiere", T.translate(0, top + 1.3, 0))
    m.socket("porte", T.translate(0, 2.0, 2.8))
    return m


@kit.model("moulin", lods=2, tags=TAGS2 + ("batiment",))
def moulin(v):
    """A tower windmill: plastered tower, thatched cap, and four lattice sails in the node 'ailes'
    (turning around its z axis, facing +z)."""
    g = v.gen
    sides = v.sides(12)
    m = Model("moulin")
    m.add(pieces.cylinder(3.2, 0.5, sides).shaded(g, 0.12), PIERRE_SOMBRE)
    m.add(pieces.lathe([(3.0, 0.4), (2.5, 5.0), (2.1, 9.0)], sides, start=0.13).shaded(g, 0.06), ENDUIT)
    m.add(pieces.cylinder(2.35, 0.3, sides).moved(0, 9.0, 0), PLANCHE_SOMBRE)
    cap = pieces.lathe([(2.6, 9.2), (2.2, 10.4), (1.2, 11.6), (0.15, 12.4)], sides).jittered(0.04, g)
    m.add(cap.shaded(g, 0.18), CHAUME)
    m.add(pieces.box(1.0, 1.9, 0.2, bevel=0.02), PLANCHE_SOMBRE, T.translate(0, 0.45, 2.95))
    glass, frames, lit = windows(m, [(0.0, 5.2, 0.55, 0.7)], 2.5, g)
    m.add(glass, VITRE)
    m.add(frames, COLOMBAGE)
    m.child("lumieres").add(lit, LUMIERE_FENETRE)
    m.add(pieces.beam((0, 9.8, 1.0), (0, 9.8, 2.9), 0.28, sides=8), PLANCHE_SOMBRE)
    ailes = m.child("ailes", T.translate(0, 9.8, 2.9))
    arms = []
    cloth = []
    for k in range(4):
        rot = T.rotate_z(k * math.pi / 2 + 0.35)
        arms.append(pieces.box(0.22, 7.6, 0.18).at(rot))
        lattice = [pieces.box(0.06, 5.6, 0.06).moved(dx, 1.8, 0.1) for dx in (0.25, 0.75, 1.25)]
        lattice += [pieces.box(1.25, 0.05, 0.05).moved(0.75, y, 0.1) for y in np.linspace(1.8, 7.4, v.detail(8, 4))]
        arms.extend(l.transformed(rot) for l in lattice)
        cloth.append(pieces.box(1.1, 5.3, 0.02).moved(0.75, 2.0, 0.14).transformed(rot))
    arms.append(pieces.cylinder(0.32, 0.4, 8).at(T.rotate_x(math.pi / 2)))
    ailes.add(merge(*arms).shaded(g, 0.1), PLANCHE)
    ailes.add(merge(*cloth).shaded(g, 0.08), TOILE_VOILE)
    return m


@kit.model("forge", lods=2, tags=TAGS2 + ("batiment", "atelier"))
def forge(v):
    """The village forge: stone walls open to the front, a slate roof on timber posts, a tall
    chimney over the hearth whose coals are the node 'braises'; anvil, trough and a rack."""
    g = v.gen
    W, D, H = 6.0, 5.0, 2.8
    m = Model("forge")
    m.add(pieces.box(W + 0.4, 0.2, D + 0.4).shaded(g, 0.12), PIERRE_SOMBRE)
    walls = [pieces.box(W, H, 0.45, bevel=0.03).moved(0, 0.2, -D / 2 + 0.22),
             pieces.box(0.45, H, D, bevel=0.03).moved(-W / 2 + 0.22, 0.2, 0),
             pieces.box(0.45, H * 0.55, D, bevel=0.03).moved(W / 2 - 0.22, 0.2, 0)]
    stone = merge(*walls).painted(lambda c, n: (1, 1, 1) if (int(c[1] / 0.3) + int((c[0] + c[2]) / 0.5)) % 2 else (0.88, 0.86, 0.83))
    m.add(stone.shaded(g, 0.12), PIERRE)
    posts = [pieces.beam((x, 0.2, D / 2 - 0.15), (x, 0.2 + H, D / 2 - 0.15), 0.22) for x in (-W / 2 + 0.2, 0.2, W / 2 - 0.2)]
    posts.append(pieces.beam((W / 2 - 0.2, 0.2 + H * 0.55, -D / 2), (W / 2 - 0.2, 0.2 + H * 0.55, D / 2), 0.18))
    posts += [pieces.beam((-W / 2, 0.2 + H, z), (W / 2, 0.2 + H, z), 0.2, up=(0, 0, 1)) for z in (-D / 2 + 0.2, D / 2 - 0.15)]
    m.add(merge(*posts).shaded(g, 0.12), COLOMBAGE)
    roof = pieces.gable_roof(W, D, 1.6, overhang=0.5, thickness=0.14)
    m.add(roof.painted(lambda c, n: (1, 1, 1) if int((c[1] + 10) / 0.22) % 2 else (0.85, 0.85, 0.88)).shaded(g, 0.1), ARDOISE,
          T.translate(0, 0.2 + H, 0))
    for sx in (-1, 1):
        m.add(pieces.section([(-D / 2, 0.0), (D / 2, 0.0), (0.0, 1.6)], 0.3).shaded(g, 0.1), PIERRE,
              T.translate(sx * (W / 2 - 0.15), 0.2 + H, 0))
    hx, hz = -W / 2 + 1.3, -D / 2 + 1.0
    m.add(pieces.box(1.8, 0.9, 1.4, bevel=0.04).shaded(g, 0.12), PIERRE, T.translate(hx, 0.2, hz))
    m.add(pieces.hip_roof(1.6, 1.2, 1.0, overhang=0.0).shaded(g, 0.1), PIERRE_SOMBRE, T.translate(hx, 1.9, hz - 0.1))
    m.add(pieces.box(1.0, 5.6, 0.9, bevel=0.03).shaded(g, 0.12), PIERRE, T.translate(hx, 2.8, hz - 0.3))
    m.add(pieces.box(1.15, 0.15, 1.05), PIERRE_SOMBRE, T.translate(hx, 8.4, hz - 0.3))
    m.child("braises").add(merge(*[pieces.rock((0.25, 0.1, 0.22), g, points=8).moved(hx + g.uniform(-0.5, 0.5), 1.1, hz + g.uniform(-0.3, 0.4))
                                   for _ in range(9)]), BRAISE)
    m.add(pieces.cylinder(0.32, 0.6, 8).shaded(g, 0.15), PLANCHE_SOMBRE, T.translate(0.6, 0.2, 0.6))
    anvil = pieces.hull([(-0.35, 0, -0.12), (0.35, 0, -0.12), (-0.35, 0, 0.12), (0.35, 0, 0.12), (-0.2, 0.18, -0.08), (0.2, 0.18, -0.08),
                         (-0.2, 0.18, 0.08), (0.2, 0.18, 0.08), (-0.4, 0.3, -0.12), (0.3, 0.3, -0.12), (-0.4, 0.3, 0.12),
                         (0.3, 0.3, 0.12), (0.55, 0.3, 0.0), (0.42, 0.22, 0.0)])
    m.add(anvil, NOIR, T.translate(0.6, 0.8, 0.6))
    m.add(pieces.box(1.2, 0.5, 0.6, bevel=0.02).shaded(g, 0.1), PLANCHE, T.translate(1.8, 0.2, -0.2))
    m.add(pieces.box(1.05, 0.05, 0.45), Material_eau(), T.translate(1.8, 0.6, -0.2))
    tools = [pieces.beam((x, 1.0, -D / 2 + 0.5), (x, 1.9, -D / 2 + 0.5), 0.04, sides=5) for x in (0.4, 0.7, 1.0, 1.3)]
    m.add(merge(*tools), NOIR)
    m.socket("fumee", T.translate(hx, 8.6, hz - 0.3))
    m.socket("enclume", T.translate(0.6, 1.1, 0.6))
    return m


def Material_eau():
    return M("eau", 0x2E5866, 0.1)


# ---------------------------------------------------------------------- the waterfront
PIER_W, PIER_L, PIER_POST = 2.6, 4.0, 2.6


def pier_segment(m, g, end: bool):
    deck = []
    n = int(PIER_L / 0.3)
    for k in range(n):
        p = pieces.plank(PIER_W, 0.28, 0.07, g, wobble=0.02).at(T.translate(0, PIER_POST, -PIER_L / 2 + (k + 0.5) * PIER_L / n),
                                                                  T.rotate_y(g.uniform(-0.015, 0.015)))
        s = (1.0, 0.9, 0.82)[int(g.integers(0, 3))]
        deck.append(p.painted((s, s, s)).shaded(g, 0.06))
    m.add(merge(*deck), PLANCHE)
    posts, beams = [], []
    for z in (-PIER_L / 2 + 0.2, PIER_L / 2 - 0.2):
        for sx in (-1, 1):
            top = PIER_POST + (0.55 if end and z > 0 else 0.0)
            posts.append(pieces.beam((sx * (PIER_W / 2 - 0.1), 0.0, z), (sx * (PIER_W / 2 - 0.1), top, z), 0.24, sides=8))
        beams.append(pieces.beam((-PIER_W / 2, PIER_POST - 0.12, z), (PIER_W / 2, PIER_POST - 0.12, z), 0.16, up=(0, 0, 1)))
    for sx in (-1, 1):
        beams.append(pieces.beam((sx * (PIER_W / 2 - 0.1), PIER_POST - 0.25, -PIER_L / 2), (sx * (PIER_W / 2 - 0.1), PIER_POST - 0.25, PIER_L / 2), 0.14))
        beams.append(pieces.beam((sx * (PIER_W / 2 - 0.1), 0.6, -PIER_L / 2 + 0.2), (sx * (PIER_W / 2 - 0.1), PIER_POST - 0.3, PIER_L / 2 - 0.2), 0.1))
    m.add(merge(*posts).painted(lambda c, n: (0.7, 0.72, 0.7) if c[1] < 1.2 else (1, 1, 1)).shaded(g, 0.12), POTEAU)
    m.add(merge(*beams).shaded(g, 0.1), PLANCHE_SOMBRE)


@kit.model("ponton", variants=2, tags=TAGS1 + ("batiment", "port"))
def ponton(v):
    """A 4 m segment of the wooden pier, to put end to end along z. The posts stand on the sea bed
    (the origin); socket_pont is the middle of the deck."""
    m = Model("ponton")
    pier_segment(m, v.gen, end=False)
    m.socket("pont", T.translate(0, PIER_POST + 0.07, 0))
    return m


@kit.model("ponton_bout", tags=TAGS1 + ("batiment", "port"))
def ponton_bout(v):
    """The end of the pier: a segment with mooring posts, a coil of rope and a lamp post."""
    g = v.gen
    m = Model("ponton_bout")
    pier_segment(m, g, end=True)
    m.add(merge(*[pieces.torus(0.18 - k * 0.01, 0.025, 10, 4).moved(0.6, PIER_POST + 0.1 + k * 0.045, 0.8) for k in range(3)]), CORDE)
    lamp = Model("x")
    lampadaire_into(lamp, g, 2.4)
    for mesh, mat in lamp.root.parts:
        m.add(mesh, mat, T.translate(-PIER_W / 2 + 0.25, PIER_POST + 0.07, 0.0))
    m.child("lumiere", T.translate(-PIER_W / 2 + 0.25, PIER_POST + 0.07, 0.0)).add(lamp_light(2.4), LUMIERE_LAMPE)
    m.socket("pont", T.translate(0, PIER_POST + 0.07, 0))
    return m


def lampadaire_into(m, g, height):
    m.add(pieces.beam((0, 0, 0), (0, height, 0), 0.12, sides=6).shaded(g, 0.1), COLOMBAGE)
    m.add(pieces.beam((0, height - 0.05, 0), (0.6, height - 0.05, 0), 0.08), COLOMBAGE)
    m.add(pieces.beam((0.05, height - 0.5, 0), (0.4, height - 0.08, 0), 0.05), COLOMBAGE)
    lantern_cage(m, T.translate(0.55, height - 0.62, 0))


def lantern_cage(m, at, s=1.0):
    parts = [pieces.box(0.3 * s, 0.04 * s, 0.3 * s), pieces.box(0.26 * s, 0.04 * s, 0.26 * s).moved(0, 0.36 * s, 0),
             pieces.cone(0.22 * s, 0.14 * s, 4, start=math.pi / 4).moved(0, 0.4 * s, 0),
             pieces.torus(0.05 * s, 0.012 * s, 8, 4).at(T.translate(0, 0.58 * s, 0), T.rotate_x(math.pi / 2))]
    for sx in (-1, 1):
        for sz in (-1, 1):
            parts.append(pieces.box(0.03 * s, 0.36 * s, 0.03 * s).moved(sx * 0.12 * s, 0.02 * s, sz * 0.12 * s))
    m.add(merge(*parts).transformed(at), NOIR)


def lamp_light(height, s=1.0):
    return pieces.box(0.2 * s, 0.3 * s, 0.2 * s).moved(0.55, height - 0.62 + 0.05 * s, 0)


@kit.model("lampadaire", tags=TAGS2 + ("decor", "lumiere"))
def lampadaire(v):
    """A wooden lamp post with a hanging lantern (the light is the node 'lumiere')."""
    m = Model("lampadaire")
    lampadaire_into(m, v.gen, 2.6)
    m.child("lumiere").add(lamp_light(2.6), LUMIERE_LAMPE)
    m.socket("lumiere", T.translate(0.55, 2.6 - 0.45, 0))
    return m


@kit.model("lanterne", tags=TAGS1 + ("decor", "lumiere", "outil"))
def lanterne(v):
    """A hand lantern: an iron cage around a glowing glass, a ring to hold it (socket_grip)."""
    m = Model("lanterne")
    lantern_cage(m, T.identity(), 0.8)
    m.add(pieces.box(0.18, 0.24, 0.18).moved(0, 0.04, 0), VITRE)
    m.child("lumiere").add(pieces.box(0.2, 0.26, 0.2).moved(0, 0.03, 0), LUMIERE_LAMPE)
    m.socket("grip", T.translate(0, 0.47, 0))
    return m


# ---------------------------------------------------------------------- the caravel
@kit.model("caravelle", lods=2, tags=TAGS2 + ("bateau",))
def caravelle(v):
    """A caravel of the age of iron, bow towards +z: planked hull with a wale, deck, castles fore
    and aft, three masts (two square sails, a lateen on the mizzen), bowsprit, shrouds and a flag.
    socket_flottaison marks the waterline."""
    g = v.gen
    L, B, D = 20.0, 6.0, 3.4
    shape = dict(bow=1.9, stern=0.5, sheer=0.45, bottom=1.7)
    ship = Model("caravelle")
    hull = pieces.boat_hull(L, B, D, stations=v.detail(20, 11), across=v.detail(8, 5), thickness=0.15, **shape)
    wale = lambda c, n: (0.55, 0.45, 0.38) if 1.9 < c[1] < 2.3 or c[1] < 1.2 else ((1, 1, 1) if int(c[1] / 0.35) % 2 else (0.88, 0.86, 0.84))
    ship.add(hull.painted(wale).shaded(g, 0.08), COQUE)
    half_beam, gunwale = pieces.hull_shape(L, B, D, **shape)
    xs = np.linspace(-L / 2 + 0.3, L / 2 - 1.4, 14)
    outline = [(x, half_beam(x) - 0.2) for x in xs] + [(x, -(half_beam(x) - 0.2)) for x in xs[::-1]]
    deck_y = D - 0.5
    deck = pieces.extrude(outline, 0.12).moved(0, deck_y, 0)
    ship.add(deck.painted(lambda c, n: (1, 1, 1) if int(c[2] / 0.3) % 2 else (0.88, 0.86, 0.84)).shaded(g, 0.05), PLANCHE_CLAIRE)
    aft = pieces.box(4.6, 2.0, 2 * half_beam(-L / 2 + 2.6) - 0.1, bevel=0.05).moved(-L / 2 + 2.6, deck_y, 0)
    fore = pieces.box(2.6, 1.3, 2 * half_beam(L / 2 - 3.4) - 0.2, bevel=0.05).moved(L / 2 - 3.6, gunwale(L / 2 - 3.6) - 0.2, 0)
    ship.add(merge(aft, fore).painted(lambda c, n: (1, 1, 1) if int(c[1] / 0.35) % 2 else (0.86, 0.84, 0.82)).shaded(g, 0.08), COQUE)
    rails = []
    for x0, x1, y in ((-L / 2 + 0.5, -L / 2 + 4.8, deck_y + 2.0), (L / 2 - 4.8, L / 2 - 2.4, gunwale(L / 2 - 3.6) + 1.1)):
        for side in (-1, 1):
            z = side * (half_beam((x0 + x1) / 2) - 0.25)
            rails.append(pieces.beam((x0, y + 0.6, z), (x1, y + 0.6, z), 0.08))
            rails += [pieces.beam((x, y, z), (x, y + 0.6, z), 0.06) for x in np.linspace(x0, x1, 6)]
    ship.add(merge(*rails), PLANCHE_SOMBRE)
    spars, sails, rigging = [], [], []
    masts = ((-5.2, 11.0, "lateen"), (0.6, 15.0, "square"), (5.6, 12.0, "square"))
    for x, hgt, kind in masts:
        spars.append(pieces.beam((x, 0.3, 0), (x, deck_y + hgt, 0), 0.38, sides=v.sides(8), top_scale=0.6))
        top = deck_y + hgt
        if kind == "square":
            for yy, ww, hh in ((top - 1.2, 8.0 * hgt / 15, 4.6 * hgt / 15), (top - 6.6 * hgt / 15, 9.6 * hgt / 15, 5.4 * hgt / 15)):
                spars.append(pieces.beam((x, yy, -ww / 2 - 0.3), (x, yy, ww / 2 + 0.3), 0.18, sides=6))
                s = pieces.sail(ww, hh, belly=0.9, cols=v.detail(6, 3), rows=v.detail(5, 3), gen=g, top=ww * 0.9)
                sails.append(s.at(T.translate(x + 0.15, yy - hh, 0), T.rotate_y(math.pi / 2)))
            spars.append(pieces.cylinder(0.7, 0.5, 8).moved(x, top - 2.6, 0))
        else:
            a, b = np.array((x - 4.0, deck_y + 1.8, 0)), np.array((x + 3.0, top + 1.5, 0))
            spars.append(pieces.beam(a, b, 0.14, sides=6))
            clew = np.array((x + 1.0, deck_y + 1.4, 0.0))
            grid = pieces.sheet(1, 1, 5, 4)
            pts = []
            for p in grid.vertices:
                u, vv = p[0] + 0.5, p[1] * 0.92
                q = (a + (b - a) * u) * (1 - vv) + clew * vv
                pts.append(q + np.array((0.0, 0.0, 0.8 * math.sin(math.pi * u) * math.sin(math.pi * min(1.0, vv + 0.1)))))
            sails.append(pieces.Mesh(np.array(pts), grid.faces, closed=False))
        for side in (-1, 1):
            for dx in (-1.0, 0.0, 1.0):
                rigging.append(pieces.beam((x, top - 2.4, 0), (x + dx, gunwale(x + dx) + 0.1, side * (half_beam(x + dx) - 0.05)), 0.035, sides=4))
    spars.append(pieces.beam((L / 2 - 2.0, gunwale(L / 2) - 0.2, 0), (L / 2 + 4.0, gunwale(L / 2) + 2.2, 0), 0.24, sides=v.sides(7), top_scale=0.6))
    rigging.append(pieces.beam((L / 2 + 3.9, gunwale(L / 2) + 2.15, 0), (5.6, deck_y + 12.0 - 1.0, 0), 0.04, sides=4))
    rigging.append(pieces.beam((0.6, deck_y + 15.0 - 0.3, 0), (5.6, deck_y + 12.0 - 0.3, 0), 0.04, sides=4))
    ship.add(merge(*spars).shaded(g, 0.1), PLANCHE_SOMBRE)
    ship.add(merge(*sails).shaded(g, 0.06), TOILE_VOILE)
    ship.add(merge(*rigging), CORDE)
    flag = pieces.sail(1.6, 0.9, belly=0.15, cols=4, rows=2, gen=g)
    ship.add(flag, DRAPEAU, T.translate(0.6 - 0.85, deck_y + 15.0 + 0.1, 0), T.rotate_y(0.0))
    ship.add(pieces.beam((0.6, deck_y + 15.0, 0), (0.6, deck_y + 16.1, 0), 0.06), PLANCHE_SOMBRE)
    ship.add(pieces.box(0.25, 3.0, 1.3, bevel=0.03).shaded(g, 0.1), PLANCHE_SOMBRE, T.translate(-L / 2 - 0.3, 0.1, 0))
    glass, frames, lit = windows(ship, [(-0.7, deck_y + 0.6, 0.5, 0.5), (0.7, deck_y + 0.6, 0.5, 0.5)], 0.0, g)
    stern = T.compose(T.translate(-L / 2 + 0.35, 0, 0), T.rotate_y(-math.pi / 2))
    ship.add(glass, VITRE, stern)
    ship.add(frames, COLOMBAGE, stern)
    m = Model("caravelle")
    bow = T.rotate_y(-math.pi / 2)
    for mesh, mat in ship.root.parts:
        m.add(mesh, mat, bow)
    m.child("lumieres").add(lit.transformed(T.compose(bow, stern)), LUMIERE_FENETRE)
    m.socket("flottaison", T.translate(0, 1.6, 0))
    m.socket("barre", bow, T.translate(-L / 2 + 2.6, deck_y + 2.1, 0))
    return m


# ---------------------------------------------------------------------- the islanders
SKINS = (0xE8C4A0, 0xC58F68, 0x8D5A3C, 0xF0D2B4, 0x6E4630, 0xD9A882)
HAIRS = (0x2A1E16, 0x6A4428, 0xC8A060, 0x1A1410, 0x8A8680, 0xA0502A)
CLOTHES = ((0xB8402E, 0xE6DCC8), (0x2F6A8A, 0x6E5A44), (0xD9A640, 0x4E3E30), (0x6C8A3C, 0xD8CCB0),
           (0x8A5A8A, 0x3A3A44), (0xE6DCC8, 0x5A6A7A))


def person(gen, index: int, scale: float = 1.0, child: bool = False) -> Model:
    """A stylised islander, about 1.7 m, facing +z: a common body (legs, tunic, arms, head) with
    colours, hair, a skirt or trousers and a hat chosen by index."""
    skin, hair = lin(SKINS[index % len(SKINS)]), lin(HAIRS[(index * 2 + 1) % len(HAIRS)])
    top, low = (lin(c) for c in CLOTHES[index % len(CLOTHES)])
    skirt = index % 3 == 1
    m = Model("habitant")
    body, clothes, skin_parts, hair_parts, shoes = [], [], [], [], []
    for sx in (-1, 1):
        if not skirt:
            clothes.append(pieces.lathe([(0.075, 0.08), (0.08, 0.45), (0.1, 0.85), (0.0, 0.88)], 7).moved(sx * 0.1, 0, 0).painted(low))
        else:
            skin_parts.append(pieces.cylinder(0.055, 0.6, 6).moved(sx * 0.09, 0.08, 0).painted(skin))
        shoes.append(pieces.box(0.12, 0.09, 0.24, bevel=0.02).moved(sx * 0.1, 0, 0.03))
    if skirt:
        clothes.append(pieces.lathe([(0.26, 0.45), (0.2, 0.8), (0.17, 0.95)], 9).painted(low))
    tunic = pieces.lathe([(0.2, 0.78), (0.21, 0.95), (0.23, 1.25), (0.24, 1.4), (0.12, 1.47), (0.0, 1.48)], 9)
    clothes.append(tunic.painted(top))
    clothes.append(pieces.torus(0.205, 0.025, 9, 4).moved(0, 0.95, 0).painted(low))
    for sx in (-1, 1):
        sh = np.array((sx * 0.25, 1.38, 0.0))
        el = sh + (sx * 0.06, -0.3, 0.03)
        wr = el + (sx * 0.01, -0.27, 0.07)
        clothes.append(pieces.sweep([sh, el, wr], (0.065, 0.055, 0.045), sides=6).painted(top))
        skin_parts.append(pieces.icosphere(0.05, 1).moved(*(wr + (0, -0.04, 0.01))).painted(skin))
    skin_parts.append(pieces.cylinder(0.05, 0.1, 6).moved(0, 1.44, 0).painted(skin))
    head_r = 0.12 if not child else 0.17
    head = pieces.icosphere(1.0, 1).at(T.translate(0, 1.64, 0), T.scale(head_r * 0.9, head_r * 1.08, head_r * 0.95))
    skin_parts.append(head.painted(skin))
    skin_parts.append(pieces.cone(0.025, 0.05, 4).at(T.translate(0, 1.62, head_r * 0.88), T.rotate_x(math.pi / 2)).painted(skin))
    style = index % 4
    cap = pieces.icosphere(1.0, 1).at(T.translate(0, 1.67, -0.01), T.scale(head_r * 0.98, head_r * 0.95, head_r * 1.02))
    cap = cap.displaced(lambda p: np.where(p[:, 1:2] < 1.62, p * (1, 0, 1) + (0, 1.62, 0), p))
    hair_parts.append(cap.painted(hair))
    if style == 1:
        hair_parts.append(pieces.sweep([(0, 1.66, -0.1), (0, 1.5, -0.14), (0, 1.3, -0.12)], (0.06, 0.05, 0.02), sides=5).painted(hair))
    eyes = [pieces.icosphere(0.014, 0).moved(sx * 0.04, 1.665, head_r * 0.8) for sx in (-1, 1)]
    hats = []
    if style == 2:
        hats.append(pieces.cylinder(0.24, 0.02, 12).moved(0, 1.73, 0))
        hats.append(pieces.cylinder(0.11, 0.12, 10, top=0.08).moved(0, 1.73, 0))
    elif style == 3 and not child:
        hats.append(pieces.lathe([(0.14, 1.72), (0.13, 1.8), (0.0, 1.84)], 9))
    m.add(merge(*clothes).shaded(gen, 0.08), VETEMENT)
    m.add(merge(*skin_parts).shaded(gen, 0.05), PEAU)
    m.add(merge(*hair_parts).shaded(gen, 0.12), CHEVEUX)
    m.add(merge(*shoes, *eyes), CUIR)
    if hats:
        m.add(merge(*hats).shaded(gen, 0.1), PAILLE if style == 2 else VETEMENT_CHAPEAU)
    if scale != 1.0:
        m.root.parts = [(mesh.transformed(T.scale(scale)), mat) for mesh, mat in m.root.parts]
    s = scale
    m.socket("main_droite", T.translate(0.26 * s, 0.75 * s, 0.1 * s))
    m.socket("tete", T.translate(0, 1.8 * s, 0))
    return m


VETEMENT_CHAPEAU = M("chapeau", 0x5A4A3A, 0.85, tint=True)


@kit.model("habitant", variants=6, lods=1, tags=TAGS1 + ("habitant",))
def habitant(v):
    """An islander: one body, six looks (skin, hair, clothes, skirt or trousers, hat)."""
    return person(v.gen, v.index, scale=v.gen.uniform(0.95, 1.05))


@kit.model("enfant", variants=2, tags=TAGS1 + ("habitant",))
def enfant(v):
    """A child: the same body, smaller, with a larger head."""
    return person(v.gen, v.index + 2, scale=0.62, child=True)
