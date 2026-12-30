"""Age 1, stone: what the hamlet builds and uses around the huts (smokehouse, clay oven, garden,
goat pen, path), its goats and stores, the three wrecks of the north coast, the great tree with
its lookout, the ore vein and the stone circle. The hut and the pier are in age12.

Stages of one thing share its origin and footprint: `name_a`, `name_b`, then `name`. A wreck keeps
its damage in the node 'degats' and its repair in the node 'reparation' (draw one or the other).
Fire that the engine lights is in the node 'lumiere'. Front of every model: +z."""

from __future__ import annotations

import math

import numpy as np

from age0 import FISH, PROFILES, barrel, flame, put
from age0_camp import LIEGE, lashing
from common import (ALGUE, BRAISE, BUCHE, CENDRE, CHAUME, CHAUME_PALME, CHAUME_TOIT, CORDE, ECORCE, FEUILLAGE,
                    FEUILLAGE_SOMBRE, FLAMME, HERBE, M, MEMBRURE, PIERRE, PIERRE_SOMBRE, PLANCHE, PLANCHE_CLAIRE,
                    PLANCHE_SOMBRE, POTEAU, SABLE, TAU, VOILE_SALE, Mesh, Model, T, fish, hand, kit, lin, merge, pieces,
                    plank_wall, thatch_roof)
from age1_ateliers import atelier
from age1_racks import put_down, rope_coil, spade_parts

TAGS = ("age1",)

TERRE_CUITE = M("terre_cuite", 0x8E6750, 0.97, tint=True)
ARGILE_FOUR = M("argile_four", 0x8F7056, 0.98, tint=True)
ARGILE = M("argile", 0x8D7354, 0.98)              # dug clay: an ochre earth, matt
TERRE = M("terre", 0x5E4330, 0.98, tint=True)
TERRE_BATTUE = M("terre_battue", 0xA5845C, 0.98, tint=True)
NOIR_FOUR = M("noir_four", 0x140E0A, 1.0)
PIERRE_DRESSEE = M("pierre_dressee", 0xA9A294, 0.9, tint=True)
PIERRE_LEVEE = M("pierre_levee", 0x8E8A80, 0.92, tint=True)
PEINTURE = M("ocre_peint", 0xB4562E, 0.9)
ECORCE_CLAIRE = M("ecorce_claire", 0x7C604A, 0.95)
MINERAI = M("minerai", 0x5C2C20, 0.95)            # iron ore: a dark rust red, matt
PAILLETTE = M("paillette", 0xD8B070, 0.25, 0.85)
VIVANT = M("vivant", 0xFFFFFF, 0.8, double_sided=True)     # plants and food: their colour is in COLOR_0
PELAGE = M("pelage", 0xFFFFFF, 0.9)
EAU_AUGE = M("eau_auge", 0x5E94A0, 0.08, 0.2)
BOIS_NEUF = M("bois_neuf", 0xC29A68, 0.75)
FILET = M("filet", 0xB8A47C, 0.95)

FEUILLE, FEUILLE_PALE, CHOU = lin(0x4F8E36), lin(0x86B44A), lin(0x9CC07A)
CAROTTE, CITROUILLE, TIGE = lin(0xE0741E), lin(0xE28A24), lin(0x6A7A34)
BANANE, MANGUE, MANGUE_ROUGE, FIGUE = lin(0xEAC23A), lin(0xF09028), lin(0xCE4E30), lin(0x6C3860)
FLEUR_BLANCHE, FLEUR_MAUVE = lin(0xEDE8DC), lin(0x9A78C0)


def stick(a, b, r: float, sides: int = 5) -> Mesh:
    return pieces.beam(a, b, 2 * r, sides=sides)


def stones(g, count: int, radius: float, size: float, y: float = 0.0, wobble: float = 0.06, points: int = 9) -> Mesh:
    """A ring of rough stones."""
    out = []
    for k in range(count):
        a = k * TAU / count + g.uniform(-0.08, 0.08)
        s = size * g.uniform(0.75, 1.25)
        r = radius + g.uniform(-wobble, wobble)
        out.append(pieces.rock((s, s * 0.7, s * 0.85), g, points=points, flat=0.3)
                   .at(T.translate(r * math.cos(a), y, r * math.sin(a)), T.rotate_y(-a)).shaded(g, 0.2))
    return merge(*out)


def logs(g, x: float, z: float, length: float = 0.8, rows: int = 3, r: float = 0.08, yaw: float = 0.0) -> list:
    """A stack of firewood: [(mesh, material)]."""
    wood, ends = [], []
    for row in range(rows):
        n = rows - row + 1
        for k in range(n):
            dz = (k - (n - 1) / 2) * r * 2.02
            y = r + row * r * 1.75
            L = length * g.uniform(0.9, 1.08)
            wood.append(stick((-L / 2, y, dz), (L / 2, y, dz), r * g.uniform(0.85, 1.0), 7))
            for sx in (-1, 1):
                ends.append(stick((sx * L / 2, y, dz), (sx * (L / 2 + 0.006), y, dz), r * 0.66, 7))
    at = T.compose(T.translate(x, 0, z), T.rotate_y(yaw))
    return [(merge(*wood).shaded(g, 0.18).transformed(at), BUCHE), (merge(*ends).shaded(g, 0.1).transformed(at), BOIS_NEUF)]


def hanging_fish(g, at, length: float = 0.3) -> list:
    """A smoked fish hanging head down from the point at: [(mesh, material)]."""
    catch = fish(g, length, length * 0.24, length * 0.14, PROFILES["slim"], (lin(0x8A5A2C), lin(0xD8A860)),
                 dorsal=(0.35, 0.55, 0.25), sections=6, sides=6)
    hang = T.compose(T.translate(*at), T.translate(0, -length * 0.55, 0), T.rotate_x(math.pi / 2),
                     T.translate(0, -length * 0.12, 0))
    return [(mesh.transformed(hang), mat) for mesh, mat in catch.root.parts]


def pot(g, kind: int = 0, s: float = 1.0) -> list:
    """A pot of fired clay standing on y = 0: 0 a jar with its lid, 1 a two-handled pot, 2 bowls."""
    if kind == 0:
        body = pieces.lathe([(0.09, 0.0), (0.17, 0.08), (0.19, 0.2), (0.15, 0.34), (0.08, 0.4), (0.085, 0.45),
                             (0.1, 0.47), (0.08, 0.47), (0.0, 0.44)], 12).shaded(g, 0.1)
        lid = pieces.lathe([(0.105, 0.47), (0.09, 0.5), (0.03, 0.51), (0.035, 0.545), (0.0, 0.55)], 12).shaded(g, 0.1)
        band = pieces.torus(0.186, 0.007, 14, 4).moved(0, 0.22, 0)
        parts = [(merge(body, lid), TERRE_CUITE), (band, PEINTURE)]
    elif kind == 1:
        body = pieces.lathe([(0.1, 0.0), (0.18, 0.06), (0.19, 0.16), (0.16, 0.24), (0.19, 0.28), (0.16, 0.28),
                             (0.14, 0.22), (0.0, 0.18)], 12).shaded(g, 0.1)
        ears = [pieces.torus(0.055, 0.016, 8, 4, arc=math.pi).at(T.translate(sx * 0.185, 0.2, 0), T.rotate_y(sx * math.pi / 2),
                                                                  T.rotate_x(math.pi / 2)) for sx in (-1, 1)]
        parts = [(merge(body, *ears), TERRE_CUITE), (pieces.torus(0.19, 0.006, 14, 4).moved(0, 0.14, 0), PEINTURE)]
    else:
        bowls = [pieces.lathe([(0.06, 0.0), (0.14, 0.07), (0.145, 0.085), (0.13, 0.085), (0.06, 0.03), (0.0, 0.03)], 12)
                 .moved(g.uniform(-0.008, 0.008), k * 0.038, g.uniform(-0.008, 0.008)).shaded(g, 0.14) for k in range(3)]
        cup = pieces.lathe([(0.04, 0.0), (0.06, 0.1), (0.05, 0.1), (0.035, 0.02), (0.0, 0.02)], 9).moved(0.24, 0, 0.06)
        parts = [(merge(*bowls, cup.shaded(g, 0.1)), TERRE_CUITE)]
    if s != 1.0:
        parts = [(mesh.transformed(T.scale(s, s, s)), mat) for mesh, mat in parts]
    return parts


# ---------------------------------------------------------------------- smoking and firing
def standing(m, places, player, pile=None) -> None:
    """Where people stand at a workplace: sockets 'place_1', 'place_2'... for its people and 'place_joueur'
    for the player, each (x, z, look_x, look_z) turned to its work; pile: 'socket_tas', where what it makes
    is set down."""
    for name, (x, z, at_x, at_z) in [(f"place_{k + 1}", p) for k, p in enumerate(places)] + [("place_joueur", player)]:
        m.socket(name, T.translate(x, 0.0, z), T.rotate_y(math.atan2(at_x - x, at_z - z)))
    if pile:
        m.socket("tas", T.translate(pile[0], 0.0, pile[1]))


@kit.model("fumoir", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier"))
def fumoir(v):
    """The smokehouse: a small plank house on stones under thatch, its door ajar on the fish hanging
    over the embers (node 'lumiere'), a louvre for the smoke on the ridge, a rack of smoked fish
    and firewood outside. Sockets 'porte' and 'fumee'."""
    g = v.gen
    close = v.lod == 0
    w, d, h = 2.2, 1.9, 1.65
    m = Model("fumoir")
    m.add(pieces.box(w + 0.2, 0.18, d + 0.2, bevel=0.03).shaded(g, 0.15), PIERRE_SOMBRE)
    if close:
        ring = [pieces.rock((0.34, 0.2, 0.3), g, points=9).moved(x, 0.0, z).shaded(g, 0.2)
                for x in np.linspace(-w / 2 - 0.08, w / 2 + 0.08, 8) for z in (-d / 2 - 0.1, d / 2 + 0.1) if abs(x) > 0.5 or z < 0]
        m.add(merge(*ring), PIERRE)
    door = (-0.55, 0.25, 0.0, 1.42)
    m.add(plank_wall(g, w, h, openings=(door,)), PLANCHE, T.translate(0, 0.18, d / 2))
    m.add(plank_wall(g, w, h), PLANCHE, T.translate(0, 0.18, -d / 2), T.rotate_y(math.pi))
    for side in (-1, 1):
        m.add(plank_wall(g, d, h), PLANCHE, T.translate(side * w / 2, 0.18, 0), T.rotate_y(side * math.pi / 2))
        gable = pieces.section([(-d / 2, 0.0), (d / 2, 0.0), (0.0, 0.85)], 0.06)
        m.add(gable.shaded(g, 0.1), PLANCHE_SOMBRE, T.translate(side * (w / 2 - 0.02), 0.18 + h, 0))
    posts = [stick((sx * (w / 2 + 0.01), 0.1, sz * (d / 2 + 0.01)), (sx * (w / 2 + 0.01), 0.2 + h, sz * (d / 2 + 0.01)), 0.07, 6)
             for sx in (-1, 1) for sz in (-1, 1)]
    posts += [stick((x, 0.18, d / 2 + 0.03), (x, 0.18 + 1.46, d / 2 + 0.03), 0.045) for x in (door[0] - 0.04, door[1] + 0.04)]
    posts.append(stick((door[0] - 0.1, 1.64, d / 2 + 0.05), (door[1] + 0.1, 1.64, d / 2 + 0.05), 0.055))
    m.add(merge(*posts).shaded(g, 0.12), POTEAU)
    thatch, poles, ties = thatch_roof(g, w, d, 0.85, overhang=0.32, rows=v.detail(4, 3), bundle=v.detail(0.17, 0.42),
                                      straws=v.detail(60, 0), stems=v.detail(3, 0))
    top = T.translate(0, 0.18 + h, 0)
    m.add(thatch, CHAUME_TOIT, top)
    m.add(poles.shaded(g, 0.1), POTEAU, top)
    m.add(ties, CORDE, top)
    # The louvre on the ridge.
    ry = 0.18 + h + 0.85
    frame = [stick((x, ry - 0.05, z), (x, ry + 0.34, z), 0.03) for x in (-0.19, 0.19) for z in (-0.12, 0.12)]
    m.add(merge(*frame), POTEAU)
    m.add(pieces.gable_roof(0.44, 0.32, 0.15, overhang=0.09, thickness=0.04).moved(0, ry + 0.34, 0).shaded(g, 0.1), PLANCHE)
    m.add(pieces.box(0.3, 0.14, 0.18).moved(0, ry + 0.08, 0), NOIR_FOUR)
    m.socket("fumee", T.translate(0, ry + 0.5, 0))
    # The door, ajar.
    leaf = merge(*[pieces.box(0.155, 1.4, 0.04, bevel=0.008).moved(0.08 + k * 0.16, 0, 0).shaded(g, 0.1) for k in range(5)])
    m.add(leaf, PLANCHE_SOMBRE, T.translate(door[0], 0.2, d / 2 + 0.04), T.rotate_y(-1.15))
    # Inside: the hearth, the poles and the fish.
    m.add(stones(g, 8, 0.3, 0.17, 0.18, points=8), PIERRE_SOMBRE, T.translate(-0.15, 0, 0.3))
    m.add(pieces.cylinder(0.26, 0.05, 9).shaded(g, 0.3), CENDRE, T.translate(-0.15, 0.18, 0.3))
    glow = m.child("lumiere")
    glow.add(merge(*[pieces.rock((0.12, 0.07, 0.1), g, points=8).moved(-0.15 + g.uniform(-0.16, 0.16), 0.22,
                                                                         0.3 + g.uniform(-0.16, 0.16)) for _ in range(7)]), BRAISE)
    glow.add(flame(g, 0.24, 0.07, (0.03, 0.0), 5).moved(-0.15, 0.24, 0.3), FLAMME)
    rods = [stick((-w / 2, y, z), (w / 2, y, z), 0.022) for y, z in ((1.45, 0.35), (1.6, -0.25))]
    m.add(merge(*rods), POTEAU)
    if close:
        for y, z in ((1.45, 0.35), (1.6, -0.25)):
            for x in np.linspace(-0.6, 0.55, 6):
                put(m, hanging_fish(g, (x, y - 0.02, z), 0.32))
    # The rack outside.
    for x in (w / 2 + 0.25, w / 2 + 1.15):
        m.add(merge(stick((x, 0, 0.55), (x, 1.45, 0.75), 0.04), stick((x, 0, 1.0), (x, 1.45, 0.75), 0.04)), POTEAU)
    m.add(stick((w / 2 + 0.18, 1.42, 0.75), (w / 2 + 1.22, 1.42, 0.75), 0.028), POTEAU)
    for k in range(5):
        put(m, hanging_fish(g, (w / 2 + 0.36 + 0.18 * k, 1.4, 0.75), 0.34))
    put(m, logs(g, -w / 2 - 0.45, 0.25, 0.75, 3, 0.085, math.pi / 2))
    m.socket("porte", T.translate(-0.15, 0, d / 2 + 0.6))
    m = m.rest(sink=0.03)
    atelier(m, g, v, ("poisson_fume", "viande_fumee"), -3.25, -0.5, 2.4)
    return m


@kit.model("four_argile", lods=2, ground=0.05, tags=TAGS + ("batiment", "atelier"))
def four_argile(v):
    """The clay oven: a dome on a ring of stones, its arched mouth to +z with the embers inside
    (node 'lumiere'), a chimney stub at the back, firewood, the baker's peel and pots drying on a
    plank. Sockets 'porte' and 'fumee'."""
    g = v.gen
    close = v.lod == 0
    sides = v.sides(16)
    m = Model("four_argile")
    m.add(pieces.cylinder(0.98, 0.5, sides).shaded(g, 0.12), PIERRE_SOMBRE)
    for row, (count, y) in enumerate(((13, 0.0), (12, 0.19), (13, 0.36))):
        m.add(stones(g, v.detail(count, 8), 0.94, 0.34 - 0.02 * row, y, 0.03, v.detail(10, 8)), PIERRE)
    m.add(pieces.cylinder(1.04, 0.07, sides).shaded(g, 0.1), PIERRE_DRESSEE, T.translate(0, 0.5, 0))
    dome = pieces.lathe([(0.9, 0.0), (0.89, 0.22), (0.78, 0.48), (0.58, 0.68), (0.32, 0.81), (0.0, 0.86)], sides)
    dome = dome.jittered(0.018, g).shaded(g, 0.13)
    m.add(dome, ARGILE_FOUR, T.translate(0, 0.56, -0.02))
    # The mouth: a vault of clay proud of the dome, black inside.
    def arch(r, z):
        return [(r * math.cos(a), 0.57 + r * math.sin(a) * 1.05, z) for a in np.linspace(0, math.pi, v.detail(11, 6))]
    m.add(pieces.sweep(arch(0.36, 0.9), 0.1, sides=6).shaded(g, 0.15), ARGILE_FOUR)
    m.add(pieces.sweep(arch(0.38, 0.74), 0.12, sides=6).shaded(g, 0.15), ARGILE_FOUR)
    mouth = [(x, y) for x, y, _ in arch(0.33, 0.0)]
    face = pieces.hull([(x, y, z) for x, y in mouth for z in (0.83, 0.87)])
    m.add(face, NOIR_FOUR)
    glow = m.child("lumiere")
    glow.add(merge(*[pieces.rock((0.13, 0.08, 0.09), g, points=8).moved(g.uniform(-0.2, 0.2), 0.57, 0.88 + g.uniform(-0.01, 0.04))
                     for _ in range(6)]), BRAISE)
    glow.add(merge(flame(g, 0.24, 0.07, (0.02, 0.0), 5).moved(-0.07, 0.6, 0.89),
                   flame(g, 0.17, 0.05, (-0.02, 0.0), 5).moved(0.1, 0.6, 0.9)), FLAMME)
    m.add(pieces.box(0.8, 0.07, 0.24, bevel=0.02).shaded(g, 0.1), PIERRE_DRESSEE, T.translate(0, 0.5, 1.03))
    m.add(pieces.cylinder(0.15, 0.42, 9, top=0.11).jittered(0.01, g).shaded(g, 0.1), ARGILE_FOUR, T.translate(0, 1.25, -0.4))
    m.add(pieces.cylinder(0.085, 0.02, 9), NOIR_FOUR, T.translate(0, 1.66, -0.4))
    m.socket("fumee", T.translate(0, 1.8, -0.4))
    put(m, logs(g, -1.5, 0.2, 0.8, 3, 0.08, math.pi / 2))
    # The peel leaning on the oven.
    m.add(merge(stick((1.3, 0.03, 0.75), (0.92, 1.25, 0.25), 0.025),
                pieces.box(0.3, 0.02, 0.36, bevel=0.005).at(T.translate(1.34, 0.02, 0.82), T.rotate_y(0.3))).shaded(g, 0.1),
          PLANCHE_CLAIRE)
    # Pots drying.
    m.add(pieces.plank(1.3, 0.34, 0.05, g).shaded(g, 0.1), PLANCHE, T.translate(1.55, 0.22, -0.35), T.rotate_y(math.pi / 2))
    for z in (-0.85, 0.15):
        m.add(pieces.rock((0.3, 0.22, 0.26), g, points=9).moved(1.55, 0.0, z).shaded(g, 0.2), PIERRE)
    for k, (z, s) in enumerate(((-0.75, 0.9), (-0.32, 0.8), (0.08, 0.7))):
        put(m, pot(g, k, s if close else s * 0.98), T.translate(1.55, 0.245, z))
    put_down(m, spade_parts(v), T.translate(-1.6, -0.09, 1.1), T.rotate_x(0.1))
    m.socket("porte", T.translate(0, 0, 1.5))
    m.rest(sink=0.04)
    standing(m, ((-0.75, 1.05, 0.0, -0.3), (0.8, 1.14, 0.0, -0.3)), (0.0, 1.75, 0.0, -0.3), (-2.3, 0.6))
    atelier(m, g, v, ("jarre", "brique", "charbon"), 0.0, -2.4)
    return m


@kit.model("poterie", variants=3, tags=TAGS + ("decor", "ressource"))
def poterie(v):
    """Fired clay, alone: a jar with its lid, a two-handled pot, a stack of bowls and a cup."""
    m = Model("poterie")
    put(m, pot(v.gen, v.index))
    return m.rest()


# ---------------------------------------------------------------------- the garden
def cabbage(g, ripe: float) -> list:
    r = 0.05 + 0.1 * ripe
    leaves = []
    for k in range(7):
        a = k * TAU / 7 + g.uniform(-0.2, 0.2)
        outer = pieces.hull([(0, 0, 0), (r * 1.7, r * 0.9, 0), (r * 1.1, r * 0.55, -r * 0.8), (r * 1.1, r * 0.55, r * 0.8),
                             (r * 0.9, r * 0.25, 0)])
        leaves.append(outer.transformed(T.rotate_y(a)).painted(FEUILLE_PALE if k % 2 else FEUILLE).shaded(g, 0.15))
    if ripe > 0.4:
        head = pieces.icosphere(r * 0.85, 1).moved(0, r * 0.85, 0).painted(CHOU).shaded(g, 0.2)
        leaves.append(head)
    return leaves


def carrot(g, ripe: float) -> list:
    out = []
    for k in range(5):
        a = k * TAU / 5 + g.uniform(-0.3, 0.3)
        out.append(pieces.blade((0.08 + 0.2 * ripe) * g.uniform(0.8, 1.2), 0.035, bend=0.45, segments=2)
                   .transformed(T.rotate_y(a)).painted(FEUILLE).shaded(g, 0.2))
    if ripe > 0.8:
        out.append(pieces.cylinder(0.022, 0.06, 6, top=0.038).moved(0, -0.02, 0).painted(CAROTTE).shaded(g, 0.1))
    return out


def pumpkin(g, at, r: float) -> list:
    ribs = [pieces.icosphere(r * 0.66, 1).at(T.translate(r * 0.42 * math.cos(k * TAU / 6), r * 0.55, r * 0.42 * math.sin(k * TAU / 6)),
                                             T.scale(1, 0.85, 1)).painted(CITROUILLE).shaded(g, 0.18) for k in range(6)]
    ribs.append(stick((0, r * 0.95, 0), (r * 0.15, r * 1.35, 0), r * 0.09).painted(TIGE))
    return [mesh.moved(*at) for mesh in ribs]


def vine_leaf(g, at, size: float) -> Mesh:
    leaf = pieces.hull([(0, 0.0, 0), (size, size * 0.3, size * 0.55), (size * 1.35, size * 0.15, 0), (size, size * 0.3, -size * 0.55),
                        (size * 0.6, size * 0.05, 0)])
    return leaf.at(T.translate(*at), T.rotate_y(g.uniform(0, TAU))).painted(FEUILLE).shaded(g, 0.2)


def garden(v, name: str, stage: int) -> Model:
    g = v.gen
    m = Model(name)
    W, D = 3.2, 2.5
    ripe = (0.0, 0.5, 1.0)[stage]
    m.add(pieces.box(W, 0.1, D, bevel=0.03).shaded(g, 0.15), TERRE)
    rows = (-0.82, -0.27, 0.3, 0.85)
    ridges = [pieces.sweep([(x, 0.09 + g.uniform(-0.008, 0.008), z) for x in np.linspace(-W / 2 + 0.1, W / 2 - 0.1, 9)], 0.11,
                           sides=6).jittered(0.012, g).shaded(g, 0.2) for z in rows]
    m.add(merge(*ridges), TERRE)
    border = []
    for z in (-D / 2 - 0.02, D / 2 + 0.02):
        border.append(stick((-W / 2 - 0.1, 0.08, z), (W / 2 + 0.1, 0.08, z), 0.075, 7))
    for x in (-W / 2 - 0.02, W / 2 + 0.02):
        border.append(stick((x, 0.09, -D / 2), (x, 0.09, D / 2), 0.07, 7))
    m.add(merge(*border).shaded(g, 0.15), ECORCE)
    green = []
    y = 0.18
    # Beans on their stakes, at the back.
    stakes = []
    for x in np.linspace(-W / 2 + 0.4, W / 2 - 0.4, 5):
        for sz in (-1, 1):
            stakes.append(stick((x, 0.1, rows[0] + sz * 0.16), (x + 0.02 * sz, 1.25, rows[0] - sz * 0.02), 0.018))
        height = (0.12, 0.6, 1.05)[stage]
        for k in range((3, 12, 28)[stage]):
            t = (k + 0.5) / (3, 12, 28)[stage]
            z = rows[0] + 0.16 * (1 - t * height / 1.15) * (1 if k % 2 else -1)
            green.append(vine_leaf(g, (x + g.uniform(-0.05, 0.05), 0.12 + t * height, z), 0.075 + 0.04 * ripe))
            if stage == 2 and k % 4 == 0:
                green.append(stick((x + 0.06, 0.12 + t * height, z), (x + 0.07, t * height - 0.02, z + 0.01), 0.012, 4)
                             .painted(FEUILLE_PALE))
    stakes.append(stick((-W / 2 + 0.3, 1.14, rows[0]), (W / 2 - 0.3, 1.14, rows[0]), 0.016))
    m.add(merge(*stakes).shaded(g, 0.15), POTEAU)
    for x in np.linspace(-W / 2 + 0.35, W / 2 - 0.35, 6):
        green += [mesh.moved(x, y - 0.02, rows[1]) for mesh in cabbage(g, ripe)]
    for x in np.linspace(-W / 2 + 0.28, W / 2 - 0.28, 10):
        green += [mesh.moved(x + g.uniform(-0.03, 0.03), y - 0.02, rows[2]) for mesh in carrot(g, ripe)]
    for i, x in enumerate(np.linspace(-W / 2 + 0.5, W / 2 - 0.5, 4)):
        z = rows[3] + g.uniform(-0.08, 0.08)
        for k in range((2, 4, 6)[stage]):
            a = g.uniform(0, TAU)
            green.append(vine_leaf(g, (x + 0.14 * math.cos(a), y - 0.03, z + 0.14 * math.sin(a)), 0.05 + 0.06 * ripe))
        if stage == 2 or (stage == 1 and i % 2 == 0):
            green += pumpkin(g, (x, y - 0.04, z), 0.17 * ripe * g.uniform(0.85, 1.1))
    m.add(merge(*green), VIVANT)
    # A jar for watering, at a corner.
    put(m, pot(g, 0, 0.85), T.translate(W / 2 + 0.3, 0, D / 2 - 0.2))
    if stage == 2:
        put_down(m, spade_parts(v), T.translate(-1.95, -0.09, 0.9), T.rotate_z(0.12))
    m.socket("travail", T.translate(0, 0, D / 2 + 0.5))
    m.rest(sink=0.02)
    if stage == 2:
        standing(m, ((-1.05, 1.65, -1.05, 0.0), (1.05, 1.65, 1.05, 0.0)), (0.0, 1.7, 0.0, 0.0), (2.2, 0.7))
        atelier(m, g, v, ("beche", "plant"), 0.0, -2.5, 2.8)
    return m


@kit.model("potager_a", lods=1, ground=0.05, tags=TAGS + ("batiment", "chantier"))
def potager_a(v):
    """The garden just sown: ridged soil in a frame of logs, bare bean stakes and the first sprouts.
    Same origin and footprint as potager."""
    return garden(v, "potager_a", 0)


@kit.model("potager_b", lods=1, ground=0.05, tags=TAGS + ("batiment", "chantier"))
def potager_b(v):
    """The garden growing: beans half way up, young cabbages and carrots, the first pumpkins. Same
    origin and footprint as potager."""
    return garden(v, "potager_b", 1)


@kit.model("potager", ground=0.05, tags=TAGS + ("batiment", "champ"))
def potager(v):
    """The garden ready to pick: beans, cabbages, carrots, pumpkins, a watering jar. Socket
    'travail' in front."""
    return garden(v, "potager", 2)


# ---------------------------------------------------------------------- goats
def goat(v, name: str, grazing: bool) -> Model:
    g = v.gen
    m = Model(name)
    coat, belly, mark = ((lin(0x8A6844), lin(0xD8C8A8), lin(0x4A3424)) if v.index == 0 else
                         (lin(0xE4DCCC), lin(0xF2ECE0), lin(0x8A5C38)))

    def fur(c, n):
        if n[1] < -0.35:
            return tuple(belly)
        if v.index == 1 and math.sin(c[2] * 9.0 + 1.0) * math.cos(c[0] * 7.0 + c[1] * 5.0) > 0.35:
            return tuple(mark)
        return tuple(mark if (n[1] > 0.85 and v.index == 0) else coat)

    body = pieces.sweep([(0, 0.5, -0.34), (0, 0.49, -0.24), (0, 0.44, -0.02), (0, 0.47, 0.18), (0, 0.51, 0.3)],
                        (0.09, 0.2, 0.235, 0.2, 0.11), sides=v.sides(9))
    parts = [body.painted(fur)]
    if grazing:
        neck = [(0, 0.5, 0.24), (0, 0.38, 0.42), (0, 0.24, 0.5)]
        head_at, tilt = np.array((0, 0.2, 0.53)), 0.95
    else:
        neck = [(0, 0.5, 0.22), (0, 0.6, 0.33), (0, 0.68, 0.37)]
        head_at, tilt = np.array((0, 0.71, 0.42)), 0.28
    parts.append(pieces.sweep(neck, (0.135, 0.095, 0.075), sides=v.sides(8)).painted(tuple(coat)))
    head = pieces.sweep([(0, 0.01, -0.07), (0, 0.015, 0.02), (0, -0.01, 0.1), (0, -0.025, 0.17)], (0.05, 0.078, 0.048, 0.034),
                        sides=v.sides(8)).painted(lambda c, n: tuple(belly if c[2] > 0.11 else coat))
    face = [head]
    for sx in (-1, 1):
        face.append(pieces.icosphere(0.014, 0).moved(sx * 0.062, 0.03, 0.045).painted(lin(0x16120E)))
        ear = pieces.hull([(sx * 0.05, 0.035, -0.02), (sx * 0.05, 0.015, -0.055), (sx * 0.17, 0.0, -0.05), (sx * 0.12, 0.035, -0.03),
                           (sx * 0.1, -0.005, -0.03)])
        face.append(ear.painted(tuple(coat)))
        horn = pieces.sweep([(sx * 0.03, 0.06, -0.01), (sx * 0.045, 0.12, -0.07), (sx * 0.065, 0.12, -0.15),
                             (sx * 0.085, 0.075, -0.19)], (0.024, 0.019, 0.012, 0.004), sides=5)
        face.append(horn.painted(lin(0xC8B48C)))
    beard = pieces.sweep([(0, -0.05, 0.1), (0, -0.11, 0.095), (0, -0.16, 0.07)], (0.02, 0.014, 0.002), sides=4)
    face.append(beard.painted(tuple(mark)))
    parts += [mesh.at(T.translate(*head_at), T.rotate_x(tilt)) for mesh in face]
    for sx in (-1, 1):
        for z, knee in ((0.2, 0.01), (-0.24, -0.05)):
            x = sx * 0.11
            leg = pieces.sweep([(x, 0.42, z), (x, 0.21, z + knee), (x, 0.03, z)], (0.072, 0.038, 0.03), sides=5)
            parts.append(leg.painted(tuple(coat)))
            parts.append(pieces.cylinder(0.038, 0.055, 6, top=0.031).moved(x, 0, z + 0.008).painted(lin(0x2A2018)))
    tail = pieces.sweep([(0, 0.54, -0.33), (0, 0.63, -0.39), (0, 0.67, -0.4)], (0.04, 0.025, 0.004), sides=5)
    parts.append(tail.painted(tuple(mark)))
    if v.index == 1 and not grazing:
        parts = [mesh.transformed(T.rotate_y(0.12)) for mesh in parts]
    m.add(merge(*parts).shaded(g, 0.08), PELAGE)
    return m.rest()


@kit.model("chevre", variants=2, tags=TAGS + ("animal",))
def chevre(v):
    """A goat of the hill standing, head up: brown with a pale belly, or cream with brown patches."""
    return goat(v, "chevre", False)


@kit.model("chevre_broute", variants=2, tags=TAGS + ("animal",))
def chevre_broute(v):
    """The same two goats grazing, head down."""
    return goat(v, "chevre_broute", True)


@kit.model("enclos", lods=2, ground=0.08, tags=TAGS + ("batiment", "elevage"))
def enclos(v):
    """The goat pen: a fence of posts and crooked rails, its gate open to +z, a lean-to thatched
    with palms, a water trough and a heap of grass. Sockets 'porte' and 'chevre_1' to 'chevre_3'."""
    g = v.gen
    close = v.lod == 0
    W, D = 5.2, 4.2
    m = Model("enclos")
    wood, ties = [], []

    def run(x0, z0, x1, z1):
        n = max(1, int(round(math.hypot(x1 - x0, z1 - z0) / 1.0)))
        pts = [(x0 + (x1 - x0) * k / n, z0 + (z1 - z0) * k / n) for k in range(n + 1)]
        for x, z in pts:
            wood.append(stick((x, 0.0, z), (x + g.uniform(-0.04, 0.04), 1.02 + g.uniform(-0.08, 0.08), z + g.uniform(-0.04, 0.04)),
                              0.055, v.sides(6)))
            if close:
                ties.extend([lashing((x, y, z), 0.062, 2, 0.022) for y in (0.42, 0.8)])
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            for y in (0.42, 0.8):
                wood.append(stick((ax, y + g.uniform(-0.05, 0.05), az), (bx, y + g.uniform(-0.05, 0.05), bz), 0.035))

    run(-W / 2, -D / 2, W / 2, -D / 2)
    run(-W / 2, -D / 2, -W / 2, D / 2)
    run(W / 2, -D / 2, W / 2, D / 2)
    run(-W / 2, D / 2, -0.65, D / 2)
    run(0.65, D / 2, W / 2, D / 2)
    # The gate, swung open.
    gate = [stick((0.0, y, 0.0), (1.2, y, 0.0), 0.03) for y in (0.24, 0.55, 0.86)]
    gate += [stick((x, 0.14, 0.0), (x, 0.96, 0.0), 0.035) for x in (0.02, 1.2)]
    gate.append(stick((0.02, 0.24, 0.0), (1.18, 0.86, 0.0), 0.025))
    at = T.compose(T.translate(-0.65, 0, D / 2), T.rotate_y(-1.9))
    wood += [mesh.transformed(at) for mesh in gate]
    m.add(merge(*wood).shaded(g, 0.18), POTEAU)
    if ties:
        m.add(merge(*ties), CORDE)
    # The lean-to, in the back left corner.
    x0, x1, z0, z1 = -W / 2 + 0.1, -0.4, -D / 2 + 0.1, -0.5
    frame = []
    for x in (x0, x1):
        frame += [stick((x, 0, z0), (x, 1.25, z0), 0.06), stick((x, 0, z1), (x, 1.6, z1), 0.06),
                  stick((x, 1.2, z0 - 0.15), (x, 1.66, z1 + 0.2), 0.04)]
    frame += [stick((x0 - 0.1, 1.25, z0), (x1 + 0.1, 1.25, z0), 0.045), stick((x0 - 0.1, 1.6, z1), (x1 + 0.1, 1.6, z1), 0.045)]
    m.add(merge(*frame).shaded(g, 0.12), POTEAU)
    palms = []
    for row, (z, y) in enumerate(((z0 + 0.0, 1.29), (z0 + 0.55, 1.45), (z0 + 1.1, 1.6))):
        for k in range(v.detail(9, 6)):
            x = x0 - 0.05 + (x1 - x0 + 0.1) * k / (v.detail(9, 6) - 1)
            f = pieces.frond(g.uniform(0.8, 1.0), 0.28, droop=0.1, segments=v.detail(7, 4), gen=g, rise=0.0, fold=0.15, rachis=0.012)
            palms.append(f.at(T.translate(x + g.uniform(-0.08, 0.08), y + 0.06 + 0.012 * (k % 3), z + 0.55),
                              T.rotate_y(math.pi / 2), T.rotate_z(-0.28)).shaded(g, 0.2))
    m.add(merge(*palms), CHAUME_PALME)
    # Trough, water, grass.
    trough = [pieces.box(1.1, 0.06, 0.32).moved(0, 0.14, 0)]
    trough += [pieces.box(1.1, 0.2, 0.05, bevel=0.01).moved(0, 0.16, sz * 0.16) for sz in (-1, 1)]
    trough += [pieces.box(0.05, 0.2, 0.34, bevel=0.01).moved(sx * 0.55, 0.16, 0) for sx in (-1, 1)]
    trough += [pieces.box(0.1, 0.16, 0.36).moved(sx * 0.42, 0, 0) for sx in (-1, 1)]
    here = T.compose(T.translate(W / 2 - 0.55, 0, -0.2), T.rotate_y(math.pi / 2))
    m.add(merge(*trough).shaded(g, 0.15), PLANCHE_SOMBRE, here)
    m.add(pieces.box(1.0, 0.02, 0.27).moved(0, 0.28, 0), EAU_AUGE, here)
    heap = pieces.blob(1.0, g, subdivisions=v.detail(2, 1), lumpiness=0.3).at(T.translate(1.35, 0.08, -1.3), T.scale(0.55, 0.3, 0.45))
    m.add(heap.shaded(g, 0.25), CHAUME)
    if close:
        straw = [pieces.blade(g.uniform(0.2, 0.4), 0.02, bend=g.uniform(0.3, 0.8), segments=2)
                 .at(T.translate(1.35 + g.uniform(-0.45, 0.45), 0.15, -1.3 + g.uniform(-0.35, 0.35)), T.rotate_y(g.uniform(0, TAU)))
                 .painted(lin(0xC8B060)).shaded(g, 0.2) for _ in range(50)]
        m.add(merge(*straw), VIVANT)
    m.socket("porte", T.translate(0, 0, D / 2 + 0.5))
    put_down(m, rope_coil(g), T.translate(0.65, 0.98, D / 2 + 0.08))
    for k, (x, z, yaw) in enumerate(((-1.5, -1.2, 0.6), (0.7, 0.4, -1.2), (1.4, -0.6, 2.4))):
        m.socket(f"chevre_{k + 1}", T.translate(x, 0, z), T.rotate_y(yaw))
    m.rest(sink=0.04)
    standing(m, ((0.4, 0.9, 0.4, -0.6),), (-0.8, 0.9, -0.6, -0.6), (3.3, 1.5))
    atelier(m, g, v, ("lait", "viande"), 0.0, -3.2, 2.8)
    return m


# ---------------------------------------------------------------------- the path
@kit.model("chemin", variants=3, ground=0.03, tags=TAGS + ("decor", "sol"))
def chemin(v):
    """Two metres of the first path, along z: trodden earth with flat stones and tufts at its edges.
    Put them end to end."""
    g = v.gen
    m = Model("chemin")
    zs = np.linspace(-1.0, 1.0, 7)
    left = [(-0.55 - (g.uniform(-0.07, 0.07) if 0 < k < 6 else 0), z) for k, z in enumerate(zs)]
    right = [(0.55 + (g.uniform(-0.07, 0.07) if 0 < k < 6 else 0), z) for k, z in enumerate(zs)]
    ground = pieces.extrude(left + right[::-1], 0.025)
    m.add(ground.shaded(g, 0.1), TERRE_BATTUE)
    flat = []
    for k in range(6):
        x = g.uniform(-0.18, 0.18) + (0.16 if k % 2 else -0.16)
        z = -0.82 + 0.33 * k + g.uniform(-0.04, 0.04)
        s = g.uniform(0.24, 0.38)
        flat.append(pieces.rock((s, 0.05, s * g.uniform(0.7, 0.95)), g, points=12, flat=0.4)
                    .at(T.translate(x, 0.008, z), T.rotate_y(g.uniform(0, TAU))).shaded(g, 0.2))
    m.add(merge(*flat), PIERRE_DRESSEE)
    pebbles = [pieces.rock((0.06, 0.035, 0.05), g, points=7).moved(g.uniform(-0.5, 0.5), 0.015, g.uniform(-0.95, 0.95)).shaded(g, 0.2)
               for _ in range(9)]
    m.add(merge(*pebbles), PIERRE)
    tufts = []
    for _ in range(9):
        x = g.choice((-1.0, 1.0)) * g.uniform(0.5, 0.66)
        z = g.uniform(-0.9, 0.9)
        for _ in range(5):
            tufts.append(pieces.blade(g.uniform(0.08, 0.18), 0.02, bend=g.uniform(0.2, 0.7), segments=2)
                         .at(T.translate(x + g.uniform(-0.03, 0.03), 0.01, z + g.uniform(-0.03, 0.03)), T.rotate_y(g.uniform(0, TAU)))
                         .shaded(g, 0.2))
    m.add(merge(*tufts), HERBE)
    m.socket("avant", T.translate(0, 0, 1.0))
    m.socket("arriere", T.translate(0, 0, -1.0))
    return m


# ---------------------------------------------------------------------- the wrecks of the north coast
def north_wreck(v, name: str, L: float, B: float, D: float, holes: dict, heel: float, mast: float, paint: int,
                deck: tuple, cabin: bool) -> Model:
    """A beached boat of the north coast: holed planking over its ribs, heeled in the sand. holes:
    (side, plank from the keel) -> what is left of it. deck: the parts of the length decked over."""
    g = v.gen
    close = v.lod == 0
    half_beam, gunwale = pieces.hull_shape(L, B, D)
    m = Model(name)
    lie = T.compose(T.rotate_z(heel), T.rotate_y(-math.pi / 2))
    edges = (0.0, 0.3, 0.52, 0.72, 0.87, 1.0) if close else (0.0, 0.52, 0.87, 1.0)
    low, band, fresh, broken = [], [], [], []
    for side in (-1, 1):
        for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
            s0, s1 = (a, b) if side > 0 else (-b, -a)
            top = k == len(edges) - 2
            kept = holes.get((side, k if close else {0: 0, 1: 2, 2: 4}[k]), ((-0.5, 0.5),))
            tone = (0.9, 0.8, 0.96, 0.84, 1.0)[k % 5]
            for start, end in kept:
                splinter = dict(splinter=0.12, gen=g) if end - start < 0.99 else {}
                plank = pieces.strake(L, B, D, s0, s1, start, end, thickness=0.06, stations=v.detail(14, 7), lap=0.03, **splinter)
                (band if top else low).append(plank.painted((tone,) * 3).shaded(g, 0.08))
            edges_kept = [-0.5] + [x for piece in kept for x in piece] + [0.5]
            for start, end in zip(edges_kept[::2], edges_kept[1::2]):
                if end - start > 1e-6:
                    patch = pieces.strake(L, B, D, s0, s1, start, end, thickness=0.066, stations=v.detail(7, 4), lap=0.04)
                    fresh.append(patch.shaded(g, 0.1))
                    if close:        # a splinter of the lost plank, sticking out of the hole
                        x = L * (start + (end - start) * g.uniform(0.0, 0.3))
                        s = side * (a + b) / 2
                        at = np.array((x, gunwale(x) * abs(s) ** 2.2, half_beam(x) * s))
                        out = np.array((g.uniform(0.2, 0.55), g.uniform(-0.1, 0.25), side * g.uniform(0.1, 0.3)))
                        broken.append(pieces.beam(at, at + out, 0.09, 0.03).shaded(g, 0.2))
    paint_material = M("bande_epave", paint, 0.8, tint=True)
    m.add(merge(*low), PLANCHE, lie)
    m.add(merge(*band), paint_material, lie)
    ribs = []
    for x in np.linspace(-L * 0.42, L * 0.36, v.detail(9, 5)):
        for side in (-1, 1):
            us = np.linspace(0.0, 1.04, v.detail(8, 4))
            ribs.append(pieces.sweep([(x, gunwale(x) * u ** 2.2 + 0.08 * max(0.0, 1 - u), side * max(half_beam(x) * u - 0.09 * u, 0.0))
                                      for u in us], 0.055, sides=4, start=0.125))
    m.add(merge(*ribs).shaded(g, 0.1), MEMBRURE, lie)
    stern = [(half_beam(-L / 2) * u, gunwale(-L / 2) * abs(u) ** 2.2) for u in np.linspace(-1, 1, 11)]
    m.add(pieces.section(stern, 0.1).shaded(g, 0.1), PLANCHE_SOMBRE, lie, T.translate(-L / 2 + 0.05, 0, 0))
    stem = [(L * 0.34, 0.02, 0.0), (L * 0.45, 0.12, 0.0), (L * 0.5, gunwale(L / 2) * 0.6, 0.0), (L * 0.515, gunwale(L / 2) + 0.3, 0.0)]
    m.add(merge(pieces.beam((-L / 2, 0.0, 0), (L * 0.35, 0.02, 0), 0.16),
                pieces.sweep(pieces.curve(stem, 4), 0.09, sides=4, start=0.125)).shaded(g, 0.1), PLANCHE_SOMBRE, lie)
    rails = []
    for side in (-1, 1):
        xs = np.linspace(-L / 2, L / 2, v.detail(16, 8))
        rails.append(pieces.sweep([(x, gunwale(x) + 0.02, side * max(half_beam(x) - 0.02, 0.0)) for x in xs], 0.075, sides=v.sides(6)))
    m.add(merge(*rails).shaded(g, 0.1), PLANCHE_SOMBRE, lie)
    boards = []
    for start, end in deck:
        for x in np.arange(start * L, end * L, 0.27):
            half = half_beam(x) * 0.93
            boards.append(pieces.box(0.245, 0.05, 2 * half).moved(x + 0.13, gunwale(x) * 0.86, 0).shaded(g, 0.18))
    if boards:
        m.add(merge(*boards), PLANCHE_CLAIRE, lie)
    if cabin:
        x = -L * 0.3
        house = pieces.box(L * 0.2, D * 0.62, B * 0.6, bevel=0.03).moved(x, gunwale(x) * 0.86, 0).shaded(g, 0.1)
        m.add(house, PLANCHE, lie)
        m.add(pieces.box(L * 0.23, 0.09, B * 0.7, bevel=0.02).moved(x, gunwale(x) * 0.86 + D * 0.62, 0).shaded(g, 0.1),
              PLANCHE_SOMBRE, lie)
        m.add(merge(*[pieces.box(0.04, D * 0.22, B * 0.13).moved(x + L * 0.1, gunwale(x) * 0.86 + D * 0.24, sz * B * 0.14)
                      for sz in (-1, 1)]), NOIR_FOUR, lie)
    # The mast: broken in the damage, whole in the repair.
    damage, repair = m.child("degats"), m.child("reparation")
    foot = np.array((L * 0.08, 0.15, 0.0))
    stump = foot + (0.0, mast * 0.34, 0.0)
    m.add(pieces.beam(foot, stump, 0.24, sides=8).shaded(g, 0.1), POTEAU, lie)
    damage.add(merge(*[pieces.cone(0.05, 0.26, 4).moved(*(stump + (g.uniform(-0.07, 0.07), -0.04, g.uniform(-0.07, 0.07))))
                       for _ in range(4)]).shaded(g, 0.2), BOIS_NEUF, lie)
    fallen = pieces.beam((foot[0] + 0.2, D * 1.02, -B * 0.62), (foot[0] - mast * 0.5, D * 0.3, B * 0.55), 0.19, sides=7)
    damage.add(fallen.shaded(g, 0.12), POTEAU, lie)
    rag = pieces.sheet(1.5, 1.0, cols=6, rows=4, bend=lambda u, w: (0.0, -0.3 * math.sin(math.pi * u) - (0.25 if w < 0.1 and int(u * 6) % 2 else 0.0),
                                                                    0.18 * math.sin(3 * math.pi * u)))
    damage.add(rag.shaded(g, 0.15), VOILE_SALE, lie, T.translate(foot[0] - mast * 0.22, D * 0.55, B * 0.12), T.rotate_y(0.45))
    if broken:
        damage.add(merge(*broken), PLANCHE, lie)
    weed = [pieces.blade(g.uniform(0.25, 0.6), 0.09, bend=g.uniform(0.3, 0.9), segments=3)
            .at(T.translate(g.uniform(-L * 0.35, L * 0.3), 0.02, g.choice((-1.0, 1.0)) * g.uniform(B * 0.42, B * 0.62)),
                T.rotate_y(g.uniform(0, TAU))).shaded(g, 0.2) for _ in range(v.detail(26, 8))]
    damage.add(merge(*weed), ALGUE, T.rotate_y(-math.pi / 2))
    repair.add(merge(*fresh), PLANCHE_CLAIRE, lie)
    repair.add(pieces.beam(stump - (0.0, 0.05, 0.0), foot + (0.0, mast, 0.0), 0.2, sides=8).shaded(g, 0.1), BOIS_NEUF, lie)
    repair.add(lashing(tuple(stump), 0.15, 5, 0.05, 0.018), CORDE, lie)
    yard = foot + (0.0, mast * 0.86, 0.0)
    repair.add(pieces.beam(yard + (0.14, 0.0, -B * 0.42), yard + (0.14, 0.0, B * 0.42), 0.09, sides=6), BOIS_NEUF, lie)
    furled = pieces.sweep([yard + (0.16, -0.12 - 0.02 * math.sin(k * 2.1), B * (-0.38 + 0.095 * k)) for k in range(9)],
                          0.11, sides=7)
    repair.add(furled.shaded(g, 0.12), VOILE_SALE, lie)
    # The sand it lies in.
    drifts = [pieces.blob(1.0, g, subdivisions=v.detail(2, 1), lumpiness=0.2, seed=k)
              .at(T.translate(sx * B * 0.48, -0.05, g.uniform(-L * 0.22, L * 0.22)), T.scale(B * 0.24, D * 0.11, L * 0.12))
              for k, sx in enumerate((-1.0, -0.6, 0.8))]
    m.add(merge(*drifts).painted((0.72, 0.72, 0.7)).shaded(g, 0.05), SABLE)
    put(m, barrel(g), T.translate(B * 0.95, 0.0, L * 0.16), T.rotate_z(0.14))
    m.socket("chantier", T.translate(B * 0.5 + 1.2, 0, 0), T.rotate_y(-math.pi / 2))
    lowest = min(m.bounds()[0][1], -0.2)
    return m.rest(sink=-lowest if -lowest < 0.5 else 0.5)


@kit.model("epave_nord_1", lods=2, ground=0.6, tags=TAGS + ("epave", "chantier"))
def epave_nord_1(v):
    """The first wreck of the north coast: a fishing boat holed on both sides, its mast broken.
    Draw the node 'degats' until it is repaired, then 'reparation'. Socket 'chantier' beside it."""
    holes = {(1, 1): ((-0.5, -0.12), (0.2, 0.5)), (1, 2): ((-0.5, -0.18), (0.26, 0.5)), (1, 4): ((-0.5, 0.05),),
             (-1, 2): ((-0.5, 0.1), (0.34, 0.5))}
    return north_wreck(v, "epave_nord_1", 6.4, 2.3, 0.95, holes, 0.19, 3.4, 0x3E7E84, ((0.14, 0.4),), False)


@kit.model("epave_nord_2", lods=2, ground=0.6, tags=TAGS + ("epave", "chantier"))
def epave_nord_2(v):
    """The second wreck: a trading boat with a cabin aft, lying well over, her bow opened. Nodes and
    socket as epave_nord_1."""
    holes = {(1, 1): ((-0.5, 0.02),), (1, 2): ((-0.5, 0.08), (0.4, 0.5)), (1, 3): ((-0.5, 0.18), (0.36, 0.5)),
             (1, 4): ((-0.5, -0.32), (-0.05, 0.5)), (-1, 1): ((-0.5, -0.28), (-0.02, 0.5))}
    return north_wreck(v, "epave_nord_2", 8.2, 2.9, 1.25, holes, -0.27, 4.2, 0x9A3E32, ((-0.48, -0.08),), True)


@kit.model("epave_nord_3", lods=2, ground=0.6, tags=TAGS + ("epave", "chantier"))
def epave_nord_3(v):
    """The third wreck: a small open longboat, half its planks gone. Nodes and socket as
    epave_nord_1."""
    holes = {(1, 1): ((-0.5, -0.34), (0.06, 0.5)), (1, 2): ((-0.5, -0.3), (0.18, 0.5)), (1, 3): ((-0.5, -0.36), (0.3, 0.5)),
             (-1, 3): ((-0.5, -0.08), (0.2, 0.5)), (-1, 4): ((-0.5, -0.1),)}
    return north_wreck(v, "epave_nord_3", 4.8, 1.8, 0.72, holes, 0.3, 2.5, 0xB88A30, ((0.24, 0.42),), False)


# ---------------------------------------------------------------------- the great tree
@kit.model("grand_arbre", lods=2, ground=0.3, tags=TAGS + ("batiment", "point_de_vue"))
def grand_arbre(v):
    """The great tree of the lookout: a buttressed trunk, heavy limbs, layered crowns, and a railed
    plank platform six metres up, open to +z, with a ladder and a rope. Sockets 'echelle' (the foot
    of the ladder) and 'vue' (where one stands on the platform)."""
    g = v.gen
    close = v.lod == 0
    m = Model("grand_arbre")
    deck = 6.0
    trunk_path = [(0, -0.2, 0), (0.05, 1.5, -0.02), (-0.08, 3.6, 0.05), (0.04, 5.6, -0.04), (0.1, 8.2, 0.05), (0.0, 10.2, 0.0)]
    trunk = pieces.sweep(trunk_path, (1.15, 0.82, 0.72, 0.64, 0.42, 0.22), sides=v.sides(11), start=0.3)
    m.add(trunk.jittered(0.05, g).shaded(g, 0.22), ECORCE_CLAIRE)
    roots = []
    for k in range(7):
        a = k * TAU / 7 + g.uniform(-0.2, 0.2)
        reach = g.uniform(1.7, 2.4)
        roots.append(pieces.sweep([(0.5 * math.cos(a), 1.3, 0.5 * math.sin(a)), (1.1 * math.cos(a), 0.35, 1.1 * math.sin(a)),
                                   (reach * math.cos(a + 0.12), -0.12, reach * math.sin(a + 0.12))], (0.4, 0.25, 0.07),
                                  sides=v.sides(7)))
    m.add(merge(*roots).jittered(0.03, g).shaded(g, 0.22), ECORCE_CLAIRE)
    limbs, tips = [], []
    for k, (y, a, reach, rise) in enumerate(((7.0, 3.5, 4.0, 1.6), (7.4, 5.6, 3.8, 1.9), (6.6, 2.3, 3.6, 2.4),
                                             (8.6, 0.6, 3.0, 1.9), (8.8, 4.4, 2.8, 2.0), (9.6, 1.8, 2.2, 1.7))):
        end = np.array((reach * math.cos(a), y + rise, reach * math.sin(a)))
        mid = np.array((reach * 0.55 * math.cos(a + 0.15), y + rise * 0.35, reach * 0.55 * math.sin(a + 0.15)))
        limbs.append(pieces.sweep([(0.0, y - 0.5, 0.0), mid, end], (0.34, 0.2, 0.08), sides=v.sides(7)))
        tips.append(end)
    m.add(merge(*limbs).shaded(g, 0.22), ECORCE_CLAIRE)
    tips += [np.array((0.0, 10.9, 0.0)), np.array((1.2, 10.0, -1.6)), np.array((-1.4, 10.3, 0.9))]
    crowns, dark = [], []
    for i, tip in enumerate(tips):
        r = g.uniform(1.8, 2.4)
        for k in range(2):        # two smaller masses break the outline
            a = g.uniform(0, TAU)
            crowns.append(pieces.blob(r * 0.55, g, subdivisions=v.detail(1, 0), lumpiness=0.35, squash=0.6)
                          .moved(*(tip + (r * 0.85 * math.cos(a), 0.3 + 0.55 * k, r * 0.85 * math.sin(a)))))
        crowns.append(pieces.blob(r, g, subdivisions=v.detail(1, 0), lumpiness=0.28, squash=0.55).moved(*(tip + (0, 0.45, 0))))
        dark.append(pieces.blob(r * 0.72, g, subdivisions=v.detail(1, 0), lumpiness=0.3, squash=0.5)
                    .moved(*(tip + (g.uniform(-1.0, 1.0), -0.15, g.uniform(-1.0, 1.0)))))
    m.add(merge(*crowns).shaded(g, 0.24), FEUILLAGE)
    m.add(merge(*dark).shaded(g, 0.24), FEUILLAGE_SOMBRE)
    if close:
        leaves = []
        for tip in tips:
            for _ in range(30):
                d = g.normal(size=3)
                d /= np.linalg.norm(d)
                at = tip + (0, 0.45, 0) + d * (1.85, 1.0, 1.85)
                leaves.append(vine_leaf(g, at, 0.34))
        m.add(merge(*leaves), VIVANT)
    # The platform: joists, boards in front of the trunk, railing, braces.
    frame = [stick((x, deck - 0.14, 0.2), (x, deck - 0.14, 2.6), 0.08) for x in (-1.5, -0.55, 0.55, 1.5)]
    frame += [stick((-1.6, deck - 0.14, z), (1.6, deck - 0.14, z), 0.07) for z in (0.75, 2.55)]
    frame += [stick((sx * 1.45, deck - 0.14, 2.4), (sx * 0.4, deck - 1.9, 0.55), 0.09) for sx in (-1, 1)]
    frame += [stick((sx * 1.5, deck - 0.14, 0.4), (sx * 0.45, deck - 1.3, 0.1), 0.08) for sx in (-1, 1)]
    m.add(merge(*frame).shaded(g, 0.12), POTEAU)
    boards = [pieces.box(0.235, 0.06, 2.0 + g.uniform(-0.05, 0.05), bevel=0.008).moved(x, deck - 0.07, 1.6).shaded(g, 0.2)
              for x in np.linspace(-1.5, 1.5, 13)]
    m.add(merge(*boards), PLANCHE)
    rail, ties = [], []
    posts = [(-1.55, 0.65), (-1.55, 1.65), (-1.55, 2.58), (-0.55, 2.58), (0.55, 2.58), (1.55, 2.58), (1.55, 1.65), (1.55, 0.65)]
    for x, z in posts:
        rail.append(stick((x, deck - 0.1, z), (x, deck + 1.0, z), 0.045))
        ties.append(lashing((x, deck + 0.9, z), 0.055, 3, 0.02))
    for a, b in zip(posts, posts[1:]):
        for y in (0.5, 0.95):
            rail.append(stick((a[0], deck + y, a[1]), (b[0], deck + y, b[1]), 0.032))
    m.add(merge(*rail).shaded(g, 0.15), POTEAU)
    m.add(merge(*ties), CORDE)
    # The ladder, up the right side of the platform.
    ladder = [stick((x, 0.0, 3.55), (x, deck + 0.75, 2.62), 0.05) for x in (0.62, 1.24)]
    for k in range(17):
        t = (k + 0.7) / 19.5
        y, z = t * (deck + 0.75), 3.55 - t * 0.93
        ladder.append(stick((0.6, y, z), (1.26, y, z), 0.03))
    m.add(merge(*ladder).shaded(g, 0.15), PLANCHE_CLAIRE)
    m.add(pieces.rope((-1.35, deck - 0.1, 2.5), (-1.5, 0.9, 2.7), 0.028, sag=0.0, segments=8), CORDE)
    m.add(merge(*[pieces.torus(0.06, 0.03, 8, 4).moved(-1.49, 1.0 + 0.55 * k, 2.69 - 0.022 * k) for k in range(4)]), CORDE)
    # the post and peg where the watchman's conch hangs
    m.add(merge(stick((-1.55, deck + 0.95, 2.58), (-1.55, deck + 1.6, 2.58), 0.04),
                stick((-1.55, deck + 1.54, 2.58), (-1.35, deck + 1.57, 2.66), 0.022, 6)).shaded(g, 0.12), POTEAU)
    m.socket("outil_1", T.translate(-1.36, deck + 1.56, 2.66))
    m.socket("echelle", T.translate(0.93, 0, 3.9), T.rotate_y(math.pi))
    m.socket("vue", T.translate(0, deck - 0.04, 2.1))
    return m


# ---------------------------------------------------------------------- the stone circle
def standing_stone(g, height: float, width: float, detail: int = 1) -> Mesh:
    """A tall rough stone on y = 0, a little wider at its foot."""
    pts = []
    for k, t in enumerate((0.0, 0.3, 0.62, 0.88, 1.0)):
        r = width / 2 * (1.0, 1.02, 0.9, 0.7, 0.34)[k]
        for i in range(6 + detail):
            a = i * TAU / (6 + detail) + g.uniform(-0.2, 0.2)
            pts.append((r * math.cos(a) * g.uniform(0.85, 1.12), height * t + (g.uniform(-0.06, 0.06) if t else 0.0),
                        r * 0.58 * math.sin(a) * g.uniform(0.85, 1.12)))
    return pieces.hull(pts).shaded(g, 0.2)


def circle(v, name: str, raised: int) -> Model:
    """Twelve stones on a ring, the four of the seasons taller and marked; raised of them stand, the
    next ones lie beside their holes."""
    g = v.gen
    m = Model(name)
    R = 3.6
    stood, lying, holes, marks, rollers = [], [], [], [], []
    order = (0, 6, 3, 9, 1, 2, 4, 5, 7, 8, 10, 11)
    for rank, k in enumerate(order):
        a = k * TAU / 12
        season = k % 3 == 0
        height = (2.2 if season else 1.45) * g.uniform(0.92, 1.08)
        width = (0.8 if season else 0.62) * g.uniform(0.9, 1.1)
        x, z = R * math.sin(a), R * math.cos(a)
        mesh = standing_stone(g, height, width, v.detail(1, 0))
        if rank < raised:
            stood.append(mesh.at(T.translate(x, -0.03, z), T.rotate_y(a)))
            holes.append(stones(g, v.detail(7, 4), width * 0.52, 0.16, -0.02, 0.04, 8).moved(x, 0, z))
            if season:
                ring = pieces.torus(0.13, 0.022, v.detail(12, 7), 4).at(T.translate(0, height * 0.62, -width * 0.3), T.rotate_x(math.pi / 2))
                dots = [pieces.icosphere(0.035, 0).moved(0.075 * (i - (k // 3) / 2), height * 0.46, -width * 0.31)
                        for i in range(k // 3 + 1)]
                marks.append(merge(ring, *dots).at(T.translate(x, 0, z), T.rotate_y(a)))
        else:
            out = R + 0.5 + 0.2 * (rank % 2)
            lie = T.compose(T.translate(out * math.sin(a), 0.17 + width * 0.25, out * math.cos(a)), T.rotate_y(a + 1.3),
                            T.rotate_x(math.pi / 2), T.translate(0, -height / 2, 0))
            lying.append(mesh.transformed(lie))
            holes.append(pieces.cylinder(width * 0.45, 0.02, 9).moved(x, 0, z))
            for dz in (-height * 0.28, height * 0.28):
                at = T.compose(T.translate(out * math.sin(a), 0.08, out * math.cos(a)), T.rotate_y(a + 1.3))
                rollers.append(stick((-0.55, 0, dz), (0.55, 0, dz), 0.075, 7).transformed(at))
    m.add(merge(*stood), PIERRE_LEVEE)
    if lying:
        m.add(merge(*lying), PIERRE_LEVEE)
        m.add(merge(*rollers).shaded(g, 0.15), BUCHE)
    m.add(merge(*holes).shaded(g, 0.2), TERRE)
    if marks:
        m.add(merge(*marks), PEINTURE)
    # The centre: a flat stone, its gnomon, and spokes of pebbles to the four seasons.
    m.add(pieces.cylinder(0.85, 0.2, v.sides(11), top=0.72).jittered(0.025, g).shaded(g, 0.15), PIERRE_DRESSEE)
    if raised == 12:
        m.add(standing_stone(g, 0.9, 0.24, v.detail(1, 0)), PIERRE_LEVEE, T.translate(0, 0.18, 0))
        spokes = [pieces.rock((0.2, 0.09, 0.2), g, points=8, flat=0.4)
                  .moved(r * math.sin(a), 0.0, r * math.cos(a)).shaded(g, 0.2)
                  for a in (0, TAU / 4, TAU / 2, 3 * TAU / 4) for r in np.arange(1.2, R - 0.55, 0.36)]
        m.add(merge(*spokes), PIERRE)
    for k in range(4):
        a = k * TAU / 4
        m.socket(f"saison_{k + 1}", T.translate(R * math.sin(a), 0, R * math.cos(a)), T.rotate_y(a))
    return m.rest(sink=0.03)


@kit.model("cercle_pierres_a", lods=2, ground=0.08, tags=TAGS + ("monument", "chantier"))
def cercle_pierres_a(v):
    """The stone circle being raised: the four season stones and one more stand, the others lie on
    rollers by their holes. Same origin as cercle_pierres."""
    return circle(v, "cercle_pierres_a", 5)


@kit.model("cercle_pierres", lods=2, ground=0.08, tags=TAGS + ("monument",))
def cercle_pierres(v):
    """The stone circle of the hill, the calendar of the seasons: twelve stones, the four of the
    seasons taller and marked in ochre, a gnomon on the middle stone. Sockets 'saison_1' to
    'saison_4'."""
    return circle(v, "cercle_pierres", 12)


# ---------------------------------------------------------------------- the ore vein
@kit.model("filon", variants=2, lods=2, ground=0.3, tags=TAGS + ("ressource", "pierre_a_minerai"))
def filon(v):
    """A rock face with a vein of ore across it, rust and glinting, a few broken pieces at its foot.
    Stand it against the cliff."""
    g = v.gen
    m = Model("filon")
    blocks = []
    for x, y, z, s in ((-0.55, 0.0, -0.1, (1.2, 1.7, 0.8)), (0.45, 0.0, -0.2, (1.3, 2.2, 0.9)), (0.0, 0.0, -0.45, (2.2, 1.5, 0.8))):
        blocks.append(pieces.rock(s, g, points=v.detail(30, 16), flat=0.2, sink=0.15)
                      .at(T.translate(x + g.uniform(-0.1, 0.1), y, z), T.rotate_y(g.uniform(-0.3, 0.3))).shaded(g, 0.18))
    wall = merge(*blocks)
    m.add(wall, PIERRE)
    vein, glints = [], []
    for k in range(v.detail(22, 10)):
        t = k / (v.detail(22, 10) - 1)
        x = -0.95 + 1.9 * t + g.uniform(-0.07, 0.07)
        y = 0.35 + 0.9 * t + 0.16 * math.sin(t * 9 + v.index * 2) + g.uniform(-0.05, 0.05)
        near = wall.vertices[np.hypot(wall.vertices[:, 0] - x, wall.vertices[:, 1] - y) < 0.45]
        if not len(near):
            continue
        z = float(near[:, 2].max()) - 0.06
        s = g.uniform(0.22, 0.34)
        vein.append(pieces.rock((s * 1.3, s * 0.8, s), g, points=9, flat=0.1).moved(x, y - s * 0.4, z).shaded(g, 0.3))
        for _ in range(2):
            glints.append(pieces.rock((0.08, 0.08, 0.08), g, points=6).moved(x + g.uniform(-0.1, 0.1), y + g.uniform(-0.1, 0.1),
                                                                               z + s * 0.42))
    m.add(merge(*vein), MINERAI)
    m.add(merge(*glints), PAILLETTE)
    chips, ore = [], []
    for k in range(9):
        s = g.uniform(0.1, 0.24)
        r = pieces.rock((s, s * 0.7, s), g, points=9).moved(g.uniform(-0.9, 0.9), 0.0, g.uniform(0.45, 0.85)).shaded(g, 0.25)
        (ore if k % 3 == 0 else chips).append(r)
    m.add(merge(*chips), PIERRE_SOMBRE)
    m.add(merge(*ore), MINERAI)
    m.socket("travail", T.translate(0, 0, 1.3), T.rotate_y(math.pi))
    return m


# ---------------------------------------------------------------------- stores
@kit.model("pierre_taillee", variants=2, tags=TAGS + ("ressource",))
def pierre_taillee(v):
    """A stack of stones squared with the stone axe, with their chips."""
    g = v.gen
    m = Model("pierre_taillee")
    blocks = []
    for row, count in enumerate((3, 2) if v.index == 0 else (3, 2, 1)):
        for k in range(count):
            x = (k - (count - 1) / 2) * 0.34 + g.uniform(-0.02, 0.02)
            blocks.append(pieces.box(0.31, 0.17, 0.24, bevel=0.025).jittered(0.012, g)
                          .at(T.translate(x, row * 0.172, g.uniform(-0.02, 0.02)), T.rotate_y(g.uniform(-0.1, 0.1))).shaded(g, 0.18))
    m.add(merge(*blocks), PIERRE_DRESSEE)
    chips = [pieces.rock((0.08, 0.04, 0.06), g, points=6).moved(g.uniform(-0.65, 0.65), 0.0, g.uniform(0.14, 0.34)).shaded(g, 0.2)
             for _ in range(12)]
    m.add(merge(*chips), PIERRE_DRESSEE)
    return m.rest()


@kit.model("argile", variants=2, tags=TAGS + ("ressource",))
def argile(v):
    """Clay dug from the bank: wet lumps in a heap, a digging stick."""
    g = v.gen
    m = Model("argile")
    lumps = [pieces.blob(1.0, g, subdivisions=1, lumpiness=0.22, seed=v.index * 7 + k)
             .at(T.translate(0.2 * math.cos(k * 2.4) * (k % 3 > 0), 0.07 + (0.13 if k == 0 else 0.0), 0.18 * math.sin(k * 2.4) * (k % 3 > 0)),
                 T.scale(0.17, 0.11, 0.15)).shaded(g, 0.15) for k in range(7)]
    m.add(merge(*lumps), ARGILE)
    m.add(merge(stick((0.2, 0.05, 0.25), (-0.12, 0.55, -0.05), 0.018),
                pieces.cone(0.03, 0.12, 5).at(T.translate(0.2, 0.05, 0.25), T.rotate_x(math.pi * 0.8), T.rotate_z(-0.4))).shaded(g, 0.1),
          PLANCHE_CLAIRE)
    return m.rest()


def leaf_mat(g) -> list:
    """Three big leaves laid across one another, to set food on: [(mesh, material)]."""
    leaves = [pieces.frond(0.7, 0.3, droop=0.02, segments=6, gen=g, rise=0.0, fold=0.12, rachis=0.012)
              .at(T.translate(0, 0.012 + 0.005 * k, 0), T.rotate_y(k * 2.1 + 0.4), T.translate(-0.34, 0, 0)).shaded(g, 0.18)
              for k in range(3)]
    return [(merge(*leaves), CHAUME_PALME)]


@kit.model("fruits", variants=2, tags=TAGS + ("ressource",))
def fruits(v):
    """The island's fruit on big leaves: bananas, mangoes, figs."""
    g = v.gen
    m = Model("fruits")
    put(m, leaf_mat(g))
    food = []
    for k in range(6):
        a = k * TAU / 6 + g.uniform(-0.2, 0.2) + v.index
        food.append(pieces.icosphere(0.065, 1).at(T.translate(0.15 * math.cos(a), 0.09, 0.15 * math.sin(a)), T.rotate_y(a),
                                                  T.scale(1.25, 0.95, 0.95)).painted(MANGUE if k % 3 else MANGUE_ROUGE).shaded(g, 0.2))
    for k in range(5):
        spread = (k - 2) * 0.042
        food.append(pieces.sweep([(-0.14, 0.14, spread * 0.4), (0.0, 0.18 + 0.004 * k, spread), (0.14, 0.15, spread * 1.5)],
                                 (0.014, 0.03, 0.01), sides=6).at(T.rotate_y(v.index * 1.4)).painted(BANANE).shaded(g, 0.15))
    for k in range(5):
        a = g.uniform(0, TAU)
        food.append(pieces.icosphere(0.035, 0).moved(0.08 * math.cos(a), 0.12 + 0.02 * (k % 2), 0.1 + 0.08 * math.sin(a))
                    .painted(FIGUE).shaded(g, 0.2))
    m.add(merge(*food), VIVANT)
    return m.rest()


@kit.model("legumes", variants=2, tags=TAGS + ("ressource",))
def legumes(v):
    """The garden's vegetables on big leaves: cabbage, carrots, a small pumpkin."""
    g = v.gen
    m = Model("legumes")
    put(m, leaf_mat(g))
    food = [mesh.moved(-0.11, 0.07, -0.05) for mesh in cabbage(g, 0.75)]
    food += pumpkin(g, (0.13, 0.04, -0.07), 0.11)
    for k in range(6):
        x = -0.12 + 0.045 * k + g.uniform(-0.01, 0.01)
        food.append(pieces.sweep([(x, 0.13 + 0.005 * (k % 2), 0.02), (x + 0.03, 0.12, 0.22)], (0.028, 0.006), sides=6)
                    .painted(CAROTTE).shaded(g, 0.15))
        for d in (-0.03, 0.03):
            food.append(stick((x, 0.13, 0.02), (x + d, 0.17, -0.06), 0.006, 3).painted(FEUILLE))
    if v.index:
        food = [mesh.transformed(T.rotate_y(2.2)) for mesh in food]
    m.add(merge(*food), VIVANT)
    return m.rest()


@kit.model("herbes", variants=2, tags=TAGS + ("ressource",))
def herbes(v):
    """Healing herbs tied in bunches and laid on a flat stone, some in flower."""
    g = v.gen
    m = Model("herbes")
    m.add(pieces.rock((0.7, 0.07, 0.48), g, points=16, flat=0.4).shaded(g, 0.18), PIERRE)
    for b, x in enumerate((-0.19, 0.02, 0.22)):
        parts = []
        for k in range(16):
            dx, h = g.uniform(-0.07, 0.07), g.uniform(0.28, 0.36)
            tip = (dx, 0.015 + abs(g.uniform(0, 0.05)), h - 0.16)
            parts.append(stick((dx * 0.15, 0.02, -0.16), tip, 0.004, 3).painted(TIGE))
            if (b + v.index) % 3 == 2:
                parts.append(pieces.icosphere(0.017, 0).moved(*tip).painted(FLEUR_MAUVE if v.index else FLEUR_BLANCHE))
            else:
                for t in (0.6, 0.95):
                    parts.append(vine_leaf(g, (tip[0] * t, tip[1], -0.16 + (tip[2] + 0.16) * t), 0.028))
        m.add(merge(*parts), VIVANT, T.translate(x, 0.06, 0.02), T.rotate_y(g.uniform(-0.25, 0.25)))
        m.add(pieces.torus(0.022, 0.007, 8, 4).at(T.translate(x, 0.085, -0.11), T.rotate_x(math.pi / 2)), CORDE)
    return m.rest()


# ---------------------------------------------------------------------- the net
def hoop_net(g, segments: int = 14) -> list:
    """A hand net: a handle along +y from the origin, the hoop at its end in the x-y plane, the bag
    of knotted cord hanging towards -z. [(mesh, material)]."""
    reach, R = 1.45, 0.3
    centre = np.array((0.0, reach + R, 0.0))
    wood = [stick((0, 0, 0), (0, reach, 0), 0.022, 7)]
    wood.append(pieces.torus(R, 0.018, segments, 5).at(T.translate(*centre), T.rotate_x(math.pi / 2)))
    cords, depth = [], 0.36
    levels = ((1.0, 0.0), (0.86, 0.5), (0.58, 0.82), (0.2, 1.0))
    rings = [[centre + (R * s * math.cos(a), R * s * math.sin(a), -depth * d) for a in np.arange(segments) * TAU / segments + d * 0.22]
             for s, d in levels]
    for low, high in zip(rings, rings[1:]):
        for i in range(segments):
            cords.append(stick(low[i], high[i], 0.0045, 3))
            cords.append(stick(low[(i + 1) % segments], high[i], 0.0045, 3))
    for ring in rings[1:]:
        cords += [stick(ring[i], ring[(i + 1) % segments], 0.0045, 3) for i in range(segments)]
    bands = [pieces.torus(0.028, 0.006, 9, 4).moved(0, reach - 0.04 - 0.018 * k, 0) for k in range(4)]
    return [(merge(*wood).shaded(g, 0.1), PLANCHE_CLAIRE), (merge(*cords), FILET), (merge(*bands), CORDE)]


@kit.model("filet", ground=0.03, tags=TAGS + ("outil",))
def filet(v):
    """The hand net for the lagoon, lying on the sand."""
    m = Model("filet")
    lie = T.compose(T.translate(0, 0.36, 0), T.rotate_x(-math.pi / 2), T.translate(0, -0.9, 0))
    put(m, hoop_net(v.gen), lie)
    return m.rest()


@kit.model("filet_vue", ground=None, tags=TAGS + ("outil", "vue_fps"))
def filet_vue(v):
    """The hand net held out: the handle from the right hand (socket 'grip') to the hoop ahead."""
    g = v.gen
    m = Model("filet_vue")
    tool = m.child("outil")
    pose = T.compose(T.rotate_x(-1.22), T.rotate_z(0.2), T.translate(0, -0.28, 0))
    put(tool, hoop_net(g), pose)
    put(m.child("main"), hand(g, 0.022, 0.0), T.rotate_x(-1.22), T.rotate_z(0.2))
    m.socket("grip", T.rotate_x(-1.22), T.rotate_z(0.2))
    return m


@kit.model("filets_sechage", lods=2, ground=0.05, tags=TAGS + ("camp", "peche"))
def filets_sechage(v):
    """A long net hung to dry between poles, its corks on top and its stone weights below."""
    g = v.gen
    m = Model("filets_sechage")
    W = 3.0
    poles = [stick((sx * W / 2, 0, 0), (sx * (W / 2 + 0.06), 1.55, 0), 0.05, 6) for sx in (-1, 1)]
    poles.append(stick((0, 0, -0.03), (0.02, 1.5, -0.03), 0.04, 6))
    m.add(merge(*poles).shaded(g, 0.15), POTEAU)

    def point(u, w):
        x = -W / 2 + W * u
        sag = 0.16 * math.sin(math.pi * ((u * 2) % 1.0))
        return np.array((x, 1.45 - sag - w * 1.05, 0.06 * math.sin(u * 17 + w * 4) * w + 0.02))

    cols, rows = v.detail(20, 12), v.detail(6, 4)
    cords = []
    for i in range(cols + 1):
        for j in range(rows):
            u, w = i / cols, j / rows
            if i < cols:
                cords.append(stick(point(u, w), point(u + 1 / cols, w + 1 / rows), 0.004, 3))
            if i > 0:
                cords.append(stick(point(u, w), point(u - 1 / cols, w + 1 / rows), 0.004, 3))
    m.add(merge(*cords), FILET)
    rope = [pieces.sweep([point(k / 24, w) for k in range(25)], 0.012, sides=5) for w in (0.0, 1.0)]
    m.add(merge(*rope), CORDE)
    corks = [pieces.cylinder(0.035, 0.07, 7).at(T.translate(*point(k / 12, 0.0)), T.rotate_z(math.pi / 2), T.translate(0, -0.035, 0))
             for k in range(1, 12) if k != 6]
    m.add(merge(*corks).shaded(g, 0.15), LIEGE)
    weights = [pieces.rock((0.08, 0.07, 0.07), g, points=8).moved(*(point(k / 10, 1.0) + (0, -0.06, 0))).shaded(g, 0.2)
               for k in range(1, 10)]
    m.add(merge(*weights), PIERRE)
    return m.rest()


# ---------------------------------------------------------------------- the cast net
PLOMB = M("lest_de_pierre", 0x6E675C, 0.96)       # the weights of a net: small stones
MAILLE = M("maille", 0xD2C296, 0.95, double_sided=True)     # knotted cord seen as flat ribbons


def cord(a, b, width: float, normal=(0.0, 1.0, 0.0)) -> Mesh:
    """A cord as a flat ribbon from a to b, lying across normal: two triangles."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    side = np.cross(b - a, np.asarray(normal, dtype=float))
    length = np.linalg.norm(side)
    side = side / length * width / 2 if length > 1e-9 else np.array((width / 2, 0.0, 0.0))
    return Mesh(np.array((a - side, b - side, b + side, a + side)), [(0, 1, 2, 3)], closed=False)


def lattice(point, spokes: int, rings: int, width: float, outwards=None) -> Mesh:
    """Diamond meshes over the surface point(angle, t), t from 0 at the middle to 1 at the rim.
    outwards(p) gives the normal of the surface at p (upwards by default)."""
    grid = [[point((i + 0.5 * (j % 2)) * TAU / spokes, 0.06 + 0.94 * j / rings) for i in range(spokes)]
            for j in range(rings + 1)]
    cords = []
    for j in range(rings):
        for i in range(spokes):
            for k in (i, i - 1 if j % 2 == 0 else i + 1):
                a, b = grid[j][i], grid[j + 1][k % spokes]
                cords.append(cord(a, b, width, outwards((a + b) / 2) if outwards else (0.0, 1.0, 0.0)))
    return merge(*cords)


def leads(g, points, size: float = 0.034) -> list:
    """The lead weights of the rim."""
    beads = [pieces.icosphere(size, 0).at(T.translate(*p), T.scale(1, 0.75, 1)).shaded(g, 0.2) for p in points]
    return [(merge(*beads), PLOMB)]


def spread_net(v, name: str, radius: float, rise: float, sink: float, wave: float) -> Model:
    """The cast net open in a round: rise lifts its middle (in the air), sink lowers its rim (in
    the water)."""
    g = v.gen
    m = Model(name)

    def point(a, t):
        r = radius * t * (1 + 0.045 * math.sin(7 * a + 1.3) * t)
        y = rise * (1 - t ** 2.2) - sink * t ** 3 + wave * math.sin(5 * a + 9 * t) * t + 0.012
        return np.array((r * math.cos(a), y, r * math.sin(a)))

    m.add(lattice(point, v.detail(30, 18), v.detail(8, 5), v.detail(0.032, 0.046)), MAILLE)
    around = [point(k * TAU / 42, 1.0) for k in range(42)]
    rim = pieces.sweep(around + around[:1], 0.022, sides=4, caps=False)
    rim.closed = False
    m.add(rim, CORDE)
    put(m, leads(g, around[::2], 0.048))
    m.add(pieces.icosphere(0.07, 1).moved(0, rise + 0.02, 0).shaded(g, 0.15), CORDE)
    m.socket("corde", T.translate(0, rise + 0.05, 0))
    return m


@kit.model("epervier_ouvert", lods=2, ground=0.05, tags=TAGS + ("outil", "peche"))
def epervier_ouvert(v):
    """The cast net in flight, open in a round with its weights at the rim, its middle above. Its
    origin is the middle of the round, at the height of the rim. Socket 'corde' on top."""
    return spread_net(v, "epervier_ouvert", 1.7, 0.6, 0.0, 0.02)


@kit.model("epervier_pose", lods=2, ground=0.2, tags=TAGS + ("outil", "peche"))
def epervier_pose(v):
    """The cast net just fallen on the water (at y = 0), flat, its rim going under. Socket
    'corde' at its middle."""
    return spread_net(v, "epervier_pose", 1.85, 0.05, 0.02, 0.012)


def bunched(g, m, top, bottom: float, belly: float, strands: int = 16) -> None:
    """The net gathered and hanging: folds from top down to loops at bottom, weights at their ends."""
    top = np.asarray(top, dtype=float)
    folds, ends = [], []
    for k in range(strands):
        a = k * TAU / strands + g.uniform(-0.15, 0.15)
        out = belly * g.uniform(0.7, 1.15)
        drop = bottom * g.uniform(0.82, 1.05)
        path = [top + (0.012 * math.cos(a), 0, 0.012 * math.sin(a)),
                top + (out * 0.55 * math.cos(a), -drop * 0.35, out * 0.4 * math.sin(a)),
                top + (out * math.cos(a), -drop * 0.72, out * 0.7 * math.sin(a)),
                top + (out * 0.75 * math.cos(a + 0.25), -drop, out * 0.5 * math.sin(a + 0.25))]
        folds.append(pieces.sweep(path, 0.0065, sides=3, caps=False))
        ends.append(path)
    for first, second in zip(ends, ends[1:] + ends[:1]):
        for i in (1, 2):
            folds.append(pieces.sweep([first[i], (first[i + 1] + second[i + 1]) / 2 if i < 2 else second[i + 1]], 0.0045,
                                      sides=3, caps=False))
            folds.append(pieces.sweep([second[i], (first[i + 1] + second[i + 1]) / 2 if i < 2 else first[i + 1]], 0.0045,
                                      sides=3, caps=False))
    mesh = merge(*folds)
    mesh.closed = False
    m.add(mesh, FILET)
    put(m, leads(g, [path[-1] for path in ends], 0.021))


def two_hands(g, node, right, left, radius: float, way=(0.34, -0.78, 0.52)) -> None:
    """The player's hands, each closed around something upright at right and at left; way: where
    the right forearm goes (the left one is its mirror)."""
    put(node, hand(g, radius, 0.0, way=way), T.translate(*right))
    mirrored = [(mesh.transformed(T.scale(-1, 1, 1)), mat) for mesh, mat in hand(g, radius, 0.0, way=way)]
    put(node, mirrored, T.translate(*left))


@kit.model("epervier", ground=0.05, tags=TAGS + ("outil", "peche"))
def epervier(v):
    """The cast net laid by, in a round heap on the sand, its line coiled beside it."""
    g = v.gen
    m = Model("epervier")
    heap = []
    for k in range(5):
        r = 0.34 - 0.055 * k

        def point(a, t, k=k, r=r):
            wobble = 1 + 0.16 * math.sin(3 * a + k * 1.9)
            return np.array((r * t * wobble * math.cos(a) + 0.03 * math.sin(k * 2.3), 0.015 + 0.03 * k + 0.035 * (1 - t * t),
                             r * t * wobble * math.sin(a) + 0.03 * math.cos(k * 1.7)))

        heap.append(lattice(point, 14, 3, 0.014))
    m.add(merge(*heap), MAILLE)
    put(m, leads(g, [np.array((0.33 * math.cos(a) * g.uniform(0.85, 1.1), 0.028, 0.33 * math.sin(a) * g.uniform(0.85, 1.1)))
                     for a in np.arange(16) * TAU / 16]))
    coil = [pieces.torus(0.12 - 0.012 * k, 0.014, 14, 4).moved(0.5, 0.014 + 0.022 * k, 0.08) for k in range(3)]
    coil.append(pieces.sweep([(0.39, 0.02, 0.08), (0.2, 0.09, 0.04), (0.02, 0.19, 0.0)], 0.014, sides=4))
    m.add(merge(*coil).shaded(g, 0.1), CORDE)
    return m.rest()


@kit.model("epervier_vue", ground=None, tags=TAGS + ("outil", "vue_fps", "peche"))
def epervier_vue(v):
    """The cast net rolled, ready to throw: its neck in the right hand (socket 'grip'), a fold of
    the rim in the left."""
    g = v.gen
    m = Model("epervier_vue")
    tool = m.child("outil")
    right, left = np.array((0.14, 0.0, 0.0)), np.array((-0.2, -0.1, -0.02))
    bunched(g, tool, right + (0, 0.07, 0), 0.52, 0.19)
    tool.add(pieces.cylinder(0.03, 0.14, 8).moved(*(right - (0, 0.07, 0))).shaded(g, 0.2), FILET)
    sag = pieces.sweep(pieces.curve([right + (-0.02, -0.33, 0.02), (-0.02, -0.42, 0.01), left - (0, 0.12, 0), left + (0, 0.07, 0)], 6),
                       0.008, sides=5)
    tool.add(sag.shaded(g, 0.1), CORDE)
    bunched(g, tool, left + (0, 0.03, 0), 0.2, 0.06, 8)
    loop = pieces.sweep(pieces.curve([right + (0, 0.07, 0), right + (0.07, 0.13, 0.03), right + (0.16, -0.05, 0.12),
                                      right + (0.2, -0.45, 0.25)], 6), 0.007, sides=4)
    tool.add(loop.shaded(g, 0.1), CORDE)
    two_hands(g, m.child("main"), right, left, 0.03)
    m.socket("grip", T.translate(*right))
    return m


def catch_of_fish(g, m, centre, spread, count: int, hang: float = 0.0, big: float = 1.0) -> None:
    """Fish of the lagoon piled around centre; hang tips them head down as in a lifted net."""
    kinds = (("sardine", 0.2), ("maquereau", 0.3), ("dorade", 0.32), ("rouget", 0.26), ("perroquet", 0.3))
    for k in range(count):
        name, length = kinds[k % len(kinds)]
        length *= big
        _, height, width, profile, back, belly, _ = FISH[name]
        scale = length / FISH[name][0]
        one = fish(g, length, height * scale, width * scale, PROFILES[profile], (lin(back), lin(belly)), sections=5, sides=6)
        at = np.asarray(centre, dtype=float) + g.uniform(-1, 1, 3) * spread
        turn = T.compose(T.translate(*at), T.rotate_y(g.uniform(0, TAU)), T.rotate_x(hang * g.uniform(0.5, 1.2)),
                         T.rotate_z(math.pi / 2 * g.uniform(0.6, 1.0) * (1 if k % 2 else -1)),
                         T.translate(0, -height * scale / 2, 0))
        put(m, [(mesh.transformed(turn), mat) for mesh, mat in one.root.parts])


@kit.model("epervier_plein", ground=0.08, tags=TAGS + ("outil", "peche"))
def epervier_plein(v):
    """The cast net drawn up full on the sand: fish under the meshes, the line leading away to +z.
    Socket 'corde' where one takes it."""
    g = v.gen
    m = Model("epervier_plein")
    size = np.array((0.62, 0.3, 0.5))

    def point(a, t):
        flat = math.sin(t * math.pi / 2)
        y = size[1] * math.cos(t * math.pi / 2) ** 0.6 + 0.012
        pinch = 1.0 - 0.55 * max(0.0, math.sin(a)) ** 6 * (1 - t)
        return np.array((size[0] * flat * pinch * math.cos(a), y, size[2] * flat * math.sin(a)))

    m.add(lattice(point, 20, 5, 0.014, lambda p: p / size ** 2), MAILLE)
    put(m, leads(g, [point(k * TAU / 22, 1.0) + (0, 0.02, 0) for k in range(22)]))
    catch_of_fish(g, m, (0.0, 0.11, 0.0), (0.34, 0.05, 0.26), 8, big=1.3)
    line = pieces.sweep(pieces.curve([point(math.pi / 2, 0.15), (0.03, 0.2, 0.55), (-0.05, 0.02, 0.85), (0.06, 0.015, 1.3)], 8),
                        0.015, sides=5)
    m.add(line.shaded(g, 0.1), CORDE)
    m.socket("corde", T.translate(0.06, 0.02, 1.3))
    return m.rest()


@kit.model("epervier_plein_vue", ground=None, tags=TAGS + ("outil", "vue_fps", "peche"))
def epervier_plein_vue(v):
    """The full net held up in both hands, the fish bulging at its bottom (socket 'grip' at its
    neck)."""
    g = v.gen
    m = Model("epervier_plein_vue")
    tool = m.child("outil")
    deep, wide, apart = 0.56, 0.27, 0.19

    def point(a, t):
        # t goes from the bottom of the bag (0) to the hands (1), where it is stretched flat.
        r = wide * math.sin(math.pi * min(1.0, 0.14 + 0.62 * t)) ** 0.7 * (1 - t ** 3) + apart * t ** 3 + 0.01
        return np.array((r * math.cos(a), -deep * (1 - t) ** 1.1, r * (0.75 * (1 - t) + 0.08) * math.sin(a)))

    tool.add(lattice(point, 20, 6, 0.01, lambda p: np.array((p[0], 0.0, p[2] * 3))), MAILLE)
    rim = pieces.sweep([point(k * TAU / 16, 1.0) for k in range(17)], 0.011, sides=4, caps=False)
    rim.closed = False
    tool.add(rim, CORDE)
    catch_of_fish(g, tool, (0.0, -deep * 0.66, 0.0), (0.12, 0.08, 0.07), 6, hang=1.1)
    put(tool, leads(g, [np.array((0.17 * math.cos(a), -deep * g.uniform(0.94, 1.04), 0.13 * math.sin(a)))
                        for a in np.arange(9) * TAU / 9], 0.022))
    for x in (-apart, apart):
        tool.add(pieces.cylinder(0.024, 0.13, 6).moved(x, -0.06, 0).shaded(g, 0.15), FILET)
    tool.add(pieces.sweep(pieces.curve([(apart, 0.06, 0), (apart + 0.1, 0.12, 0.04), (apart + 0.16, -0.15, 0.16),
                                        (apart + 0.2, -0.55, 0.3)], 6), 0.008, sides=4).shaded(g, 0.1), CORDE)
    two_hands(g, m.child("main"), (apart, 0.0, 0.0), (-apart, 0.0, 0.0), 0.028, way=(0.7, -0.55, 0.45))
    m.socket("grip", T.identity())
    return m
